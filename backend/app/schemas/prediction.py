from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel


class ShapFeatureContribution(BaseModel):
    feature: str
    label: str
    value: float
    shap_value: float
    direction: str


class HorizonPrediction(BaseModel):
    horizon_hours: int
    valid_time: str
    api_temperature_c: float
    predicted_error_c: float
    ml_corrected_temperature_c: float
    lower_bound_90_c: float
    upper_bound_90_c: float
    api_rain_prob_pct: float
    ml_rain_probability_pct: float
    ml_expected_rain_mm: float
    shap_top_features: List[ShapFeatureContribution]


class ModelEvaluationRecord(BaseModel):
    model_name: str
    model_version: str
    algorithm: str
    target_variable: str
    test_period: str
    lead_time_hours: int
    baseline_mae: float | None = None
    model_mae: float | None = None
    mae_improvement_pct: float | None = None
    baseline_rmse: float | None = None
    model_rmse: float | None = None
    precision_score: float | None = None
    recall_score: float | None = None
    f1_score: float | None = None
    brier_score: float | None = None
    interval_coverage_90: float | None = None
    interval_mean_width_c: float | None = None
    sample_count: int


class HeldOutPoint(BaseModel):
    timestamp: str
    city: str
    horizon_hours: int
    observed_temp_c: float
    api_forecast_c: float
    ml_corrected_c: float
    lower_bound_c: float
    upper_bound_c: float


class PredictionLabResponse(BaseModel):
    location_name: str
    model_status: str
    active_temp_model_version: str
    active_rain_model_version: str
    trained_at: str
    training_cities: List[str]
    train_period: str
    validation_period: str
    test_period: str
    data_provenance: str
    horizon_predictions: List[HorizonPrediction]
    evaluations: List[ModelEvaluationRecord]
    held_out_series: List[HeldOutPoint]
    honest_assessment: str
    generated_at: datetime
