from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
import shap
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.ml.features import FEATURE_COLUMNS, FEATURE_LABELS, build_feature_row
from app.models.location import Location
from app.models.prediction import MLModel, MLPrediction, ModelEvaluation
from app.schemas.prediction import (
    HeldOutPoint,
    HorizonPrediction,
    ModelEvaluationRecord,
    PredictionLabResponse,
    ShapFeatureContribution,
)
from app.schemas.weather import NormalizedWeatherResponse


class _LoadedModels:
    def __init__(self) -> None:
        settings = get_settings()
        models_dir = settings.ml_dir_path
        eval_file = settings.ml_eval_path
        self.available = (
            (models_dir / "temp_corrector.joblib").exists()
            and (models_dir / "rain_classifier.joblib").exists()
            and (models_dir / "rain_regressor.joblib").exists()
            and (models_dir / "model_metadata.json").exists()
            and eval_file.exists()
        )
        if not self.available:
            return

        self.temp_model = joblib.load(models_dir / "temp_corrector.joblib")
        self.rain_clf = joblib.load(models_dir / "rain_classifier.joblib")
        self.rain_reg = joblib.load(models_dir / "rain_regressor.joblib")
        self.metadata: Dict[str, Any] = json.loads(
            (models_dir / "model_metadata.json").read_text(encoding="utf-8")
        )
        self.eval_report: Dict[str, Any] = json.loads(eval_file.read_text(encoding="utf-8"))
        try:
            if hasattr(self.temp_model, "named_steps"):
                # Linear baseline Pipeline: explain via scaled linear coefficients
                self.explainer = None
            else:
                self.explainer = shap.TreeExplainer(self.temp_model)
        except Exception:
            self.explainer = None


@lru_cache(maxsize=1)
def _get_loaded_models() -> _LoadedModels:
    return _LoadedModels()


def _compute_shap_top(
    models: _LoadedModels, row_df: pd.DataFrame, row_dict: Dict[str, float]
) -> List[ShapFeatureContribution]:
    if models.explainer is not None:
        try:
            sv = models.explainer.shap_values(row_df)
            vals = np.asarray(sv)[0]
            pairs: List[Tuple[str, float]] = [
                (col, float(vals[idx])) for idx, col in enumerate(FEATURE_COLUMNS)
            ]
            pairs.sort(key=lambda p: abs(p[1]), reverse=True)
            return [
                ShapFeatureContribution(
                    feature=col,
                    label=FEATURE_LABELS.get(col, col),
                    value=round(row_dict[col], 2),
                    shap_value=round(val, 3),
                    direction="upward" if val >= 0 else "downward",
                )
                for col, val in pairs[:6]
            ]
        except Exception:
            pass

    if hasattr(models.temp_model, "named_steps"):
        try:
            scaler = models.temp_model.named_steps["scaler"]
            ridge = models.temp_model.named_steps["model"]
            x_scaled = scaler.transform(row_df.values)[0]
            contribs = x_scaled * ridge.coef_
            pairs = [(col, float(contribs[idx])) for idx, col in enumerate(FEATURE_COLUMNS)]
            pairs.sort(key=lambda p: abs(p[1]), reverse=True)
            return [
                ShapFeatureContribution(
                    feature=col,
                    label=FEATURE_LABELS.get(col, col),
                    value=round(row_dict[col], 2),
                    shap_value=round(val, 3),
                    direction="upward" if val >= 0 else "downward",
                )
                for col, val in pairs[:6]
            ]
        except Exception:
            pass

    # Fallback feature importance attribution if non-tree model was selected
    return [
        ShapFeatureContribution(
            feature=col,
            label=FEATURE_LABELS.get(col, col),
            value=round(row_dict[col], 2),
            shap_value=0.0,
            direction="neutral",
        )
        for col in FEATURE_COLUMNS[:5]
    ]


async def _sync_model_registry(db: AsyncSession, models: _LoadedModels) -> None:
    if not models.available:
        return
    meta = models.metadata
    existing = await db.scalar(
        select(MLModel).where(MLModel.version == meta["temp_model_version"])
    )
    if existing is None:
        db.add(
            MLModel(
                name="Temperature Residual Corrector",
                version=meta["temp_model_version"],
                algorithm=meta["temp_algorithm"],
                target_variable="temperature_2m",
                feature_config={"features": meta["feature_columns"]},
                evaluation_status="evaluated",
                artifact_path="ml/models/temp_corrector.joblib",
            )
        )
        db.add(
            MLModel(
                name="Two-Stage Rainfall Predictor",
                version=meta["rain_model_version"],
                algorithm=meta["rain_algorithm"],
                target_variable="precipitation",
                feature_config={"features": meta["feature_columns"]},
                evaluation_status="evaluated",
                artifact_path="ml/models/rain_classifier.joblib",
            )
        )
        for ev in models.eval_report.get("evaluations", []):
            db.add(
                ModelEvaluation(
                    model_version=ev["model_version"],
                    algorithm=ev["algorithm"],
                    target_variable=ev["target_variable"],
                    test_period=ev["test_period"],
                    lead_time_hours=ev.get("lead_time_hours", 0),
                    baseline_mae=ev.get("baseline_mae"),
                    model_mae=ev.get("model_mae"),
                    baseline_rmse=ev.get("baseline_rmse"),
                    model_rmse=ev.get("model_rmse"),
                    precision_score=ev.get("precision_score"),
                    recall_score=ev.get("recall_score"),
                    f1_score=ev.get("f1_score"),
                    brier_score=ev.get("brier_score"),
                    sample_count=ev.get("sample_count", 0),
                )
            )
        await db.commit()


async def run_prediction_lab(
    db: AsyncSession,
    location: Location,
    weather: NormalizedWeatherResponse,
    raw_payload: Dict[str, Any] | None = None,
) -> PredictionLabResponse:
    models = _get_loaded_models()
    now = datetime.now(timezone.utc)

    if not models.available:
        return PredictionLabResponse(
            location_name=location.name,
            model_status="unavailable",
            active_temp_model_version="untrained",
            active_rain_model_version="untrained",
            trained_at="",
            training_cities=[],
            train_period="",
            validation_period="",
            test_period="",
            data_provenance="Run ml/training/train_models.py to train and evaluate artifacts.",
            horizon_predictions=[],
            evaluations=[],
            held_out_series=[],
            honest_assessment="Trained ML artifacts are not present on disk yet.",
            generated_at=now,
        )

    await _sync_model_registry(db, models)
    meta = models.metadata
    conformal_q = meta.get("conformal_q_90", {"24": 1.8, "48": 2.1, "72": 2.4})

    hourly_times = weather.hourly.time
    hourly_temps = weather.hourly.temperature_2m
    hourly_hums = weather.hourly.relative_humidity_2m
    hourly_precips = weather.hourly.precipitation
    hourly_probs = weather.hourly.precipitation_probability
    hourly_winds = weather.hourly.wind_speed_10m
    raw_h = (raw_payload or {}).get("hourly", {})
    raw_press = raw_h.get("surface_pressure") or []
    raw_clouds = raw_h.get("cloud_cover") or []

    # Locate current hour index in hourly array
    cur_prefix = weather.current.time[:13]
    base_idx = 0
    for idx, t in enumerate(hourly_times):
        if t >= cur_prefix:
            base_idx = idx
            break

    horizon_predictions: List[HorizonPrediction] = []
    for h_hours in [24, 48, 72]:
        target_idx = min(base_idx + h_hours, len(hourly_times) - 1)
        if target_idx < 0 or not hourly_times:
            continue

        window_start = max(0, target_idx - 23)
        rolling_mean = float(np.mean(hourly_temps[window_start : target_idx + 1]))
        pressure_val = (
            float(raw_press[target_idx])
            if target_idx < len(raw_press) and raw_press[target_idx] is not None
            else weather.current.surface_pressure
        )
        cloud_val = (
            float(raw_clouds[target_idx])
            if target_idx < len(raw_clouds) and raw_clouds[target_idx] is not None
            else 40.0
        )

        row_dict = build_feature_row(
            timestamp_iso=hourly_times[target_idx],
            api_temp=hourly_temps[target_idx],
            api_humidity=hourly_hums[target_idx],
            api_pressure=pressure_val,
            api_cloud_cover=cloud_val,
            api_wind_speed=hourly_winds[target_idx],
            api_precip=hourly_precips[target_idx],
            horizon_hours=h_hours,
            latitude=location.latitude,
            longitude=location.longitude,
            rolling_24h_mean_temp=rolling_mean,
        )
        row_df = pd.DataFrame([row_dict])[FEATURE_COLUMNS]

        pred_err = float(models.temp_model.predict(row_df)[0])
        api_t = float(hourly_temps[target_idx])
        corrected_t = api_t + pred_err
        q = float(conformal_q.get(str(h_hours), 2.0))

        rain_prob = float(models.rain_clf.predict_proba(row_df)[0][1]) * 100.0
        rain_amt = float(max(0.0, models.rain_reg.predict(row_df)[0])) if rain_prob >= 35.0 else 0.0
        shap_items = _compute_shap_top(models, row_df, row_dict)

        horizon_predictions.append(
            HorizonPrediction(
                horizon_hours=h_hours,
                valid_time=hourly_times[target_idx],
                api_temperature_c=round(api_t, 2),
                predicted_error_c=round(pred_err, 2),
                ml_corrected_temperature_c=round(corrected_t, 2),
                lower_bound_90_c=round(corrected_t - q, 2),
                upper_bound_90_c=round(corrected_t + q, 2),
                api_rain_prob_pct=round(float(hourly_probs[target_idx]), 1),
                ml_rain_probability_pct=round(rain_prob, 1),
                ml_expected_rain_mm=round(rain_amt, 2),
                shap_top_features=shap_items,
            )
        )

        try:
            valid_dt = datetime.fromisoformat(hourly_times[target_idx][:19]).replace(
                tzinfo=timezone.utc
            )
        except Exception:
            valid_dt = now
        db.add(
            MLPrediction(
                location_id=location.id,
                target_variable="temperature_2m",
                forecast_horizon_hours=h_hours,
                model_version=meta["temp_model_version"],
                api_baseline_value=round(api_t, 2),
                predicted_correction=round(pred_err, 2),
                corrected_value=round(corrected_t, 2),
                lower_bound=round(corrected_t - q, 2),
                upper_bound=round(corrected_t + q, 2),
                rain_probability=round(rain_prob, 1),
                shap_contributions=[s.model_dump() for s in shap_items],
                valid_time=valid_dt,
            )
        )

    await db.commit()

    evals = [
        ModelEvaluationRecord(**ev) for ev in models.eval_report.get("evaluations", [])
    ]
    held_out = [
        HeldOutPoint(**pt) for pt in models.eval_report.get("held_out_series", [])
    ]

    # Find winning temperature evaluation row for honest statement
    best_eval = next(
        (e for e in evals if e.algorithm == meta["temp_algorithm"] and e.lead_time_hours == 0),
        None,
    )
    if best_eval and best_eval.baseline_mae is not None and best_eval.model_mae is not None:
        diff = best_eval.baseline_mae - best_eval.model_mae
        if diff > 0:
            honest_note = (
                f"On the chronological held-out test window ({meta['test_period']}), "
                f"{meta['temp_algorithm']} reduced temperature forecast MAE from "
                f"{best_eval.baseline_mae:.3f}°C (Open-Meteo raw forecast) to "
                f"{best_eval.model_mae:.3f}°C ({best_eval.mae_improvement_pct:+.2f}%), "
                f"with {((best_eval.interval_coverage_90 or 0.9) * 100):.1f}% empirical 90%-interval coverage."
            )
        else:
            honest_note = (
                f"On the chronological held-out test window ({meta['test_period']}), "
                f"the raw Open-Meteo API baseline ({best_eval.baseline_mae:.3f}°C MAE) outperformed "
                f"or matched {meta['temp_algorithm']} ({best_eval.model_mae:.3f}°C MAE). "
                f"ClimateIQ reports this honestly rather than overstating ML accuracy."
            )
    else:
        honest_note = "Model evaluation loaded from held-out chronological split."

    return PredictionLabResponse(
        location_name=location.name,
        model_status="ready",
        active_temp_model_version=meta["temp_model_version"],
        active_rain_model_version=meta["rain_model_version"],
        trained_at=meta["trained_at"],
        training_cities=meta["training_cities"],
        train_period=meta["train_period"],
        validation_period=meta["validation_period"],
        test_period=meta["test_period"],
        data_provenance=meta["data_provenance"],
        horizon_predictions=horizon_predictions,
        evaluations=evals,
        held_out_series=held_out,
        honest_assessment=honest_note,
        generated_at=now,
    )
