from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.ml.prediction_service import run_prediction_lab
from app.models.prediction import MLModel, MLPrediction, ModelEvaluation
from app.schemas.prediction import ModelEvaluationRecord, PredictionLabResponse
from app.services.location_service import resolve_location
from app.services.weather_service import get_weather_for_location

router = APIRouter(tags=["ML Predictions"])


@router.post("/predictions/run", response_model=PredictionLabResponse)
async def run_predictions(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> PredictionLabResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        weather, raw = await get_weather_for_location(db, loc)
        return await run_prediction_lab(db, loc, weather, raw)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Prediction run failed: {exc}") from exc


@router.get("/predictions/latest", response_model=PredictionLabResponse)
async def latest_predictions(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> PredictionLabResponse:
    return await run_predictions(
        location_id=location_id,
        name=name,
        latitude=latitude,
        longitude=longitude,
        db=db,
    )


@router.get("/predictions/history")
async def prediction_history(
    location_id: str | None = None,
    name: str | None = None,
    limit: int = Query(30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> List[dict]:
    loc = await resolve_location(db, location_id=location_id, name=name)
    rows = (
        await db.scalars(
            select(MLPrediction)
            .where(MLPrediction.location_id == loc.id)
            .order_by(desc(MLPrediction.created_at))
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": r.id,
            "location": loc.name,
            "target_variable": r.target_variable,
            "horizon_hours": r.forecast_horizon_hours,
            "model_version": r.model_version,
            "api_baseline_value": r.api_baseline_value,
            "predicted_correction": r.predicted_correction,
            "corrected_value": r.corrected_value,
            "lower_bound": r.lower_bound,
            "upper_bound": r.upper_bound,
            "rain_probability": r.rain_probability,
            "valid_time": r.valid_time.isoformat(),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/predictions/evaluations", response_model=List[ModelEvaluationRecord])
async def evaluations(
    location_id: str | None = None,
    name: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> List[ModelEvaluationRecord]:
    loc = await resolve_location(db, location_id=location_id, name=name)
    try:
        weather, raw = await get_weather_for_location(db, loc)
        lab = await run_prediction_lab(db, loc, weather, raw)
        return lab.evaluations
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Prediction evaluation unavailable: {exc}",
        ) from exc


@router.get("/models")
async def list_models(db: AsyncSession = Depends(get_db)) -> List[dict]:
    rows = (await db.scalars(select(MLModel))).all()
    return [
        {
            "id": m.id,
            "name": m.name,
            "version": m.version,
            "algorithm": m.algorithm,
            "target_variable": m.target_variable,
            "evaluation_status": m.evaluation_status,
            "trained_at": m.trained_at.isoformat(),
        }
        for m in rows
    ]
