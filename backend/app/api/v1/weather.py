from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.ml.prediction_service import run_prediction_lab
from app.schemas.weather import (
    MapCitySnapshot,
    NormalizedWeatherResponse,
    WeatherCompareResponse,
    WeatherSummaryResponse,
)
from app.services.climate_service import calculate_climate_anomalies
from app.services.location_service import resolve_location
from app.services.risk_service import build_agriculture_advisories, evaluate_weather_risks
from app.services.weather_service import (
    compare_locations_weather,
    get_map_city_snapshots,
    get_weather_for_location,
)

router = APIRouter(prefix="/weather", tags=["Weather"])


async def _load_weather(
    db: AsyncSession,
    location_id: str | None,
    name: str | None,
    latitude: float | None,
    longitude: float | None,
    country: str,
    force_refresh: bool = False,
):
    loc = await resolve_location(
        db,
        location_id=location_id,
        name=name,
        latitude=latitude,
        longitude=longitude,
        country=country,
    )
    try:
        weather, raw = await get_weather_for_location(db, loc, force_refresh=force_refresh)
        return loc, weather, raw
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc


@router.get("/current", response_model=NormalizedWeatherResponse)
async def current_weather(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    country: str = "",
    force_refresh: bool = False,
    db: AsyncSession = Depends(get_db),
) -> NormalizedWeatherResponse:
    _, weather, _ = await _load_weather(
        db, location_id, name, latitude, longitude, country, force_refresh
    )
    return weather


@router.get("/forecast", response_model=NormalizedWeatherResponse)
async def forecast_weather(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    country: str = "",
    force_refresh: bool = False,
    db: AsyncSession = Depends(get_db),
) -> NormalizedWeatherResponse:
    _, weather, _ = await _load_weather(
        db, location_id, name, latitude, longitude, country, force_refresh
    )
    return weather


@router.get("/compare", response_model=WeatherCompareResponse)
async def compare(
    cities: str = Query("Pune,Mumbai", description="Comma-separated city names"),
    db: AsyncSession = Depends(get_db),
) -> WeatherCompareResponse:
    names = [c.strip() for c in cities.split(",") if c.strip()]
    if not names:
        names = ["Pune", "Mumbai"]
    try:
        return await compare_locations_weather(db, names)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather comparison data is temporarily unavailable: {exc}",
        ) from exc


@router.get("/map", response_model=List[MapCitySnapshot])
async def map_snapshots(db: AsyncSession = Depends(get_db)) -> List[MapCitySnapshot]:
    return await get_map_city_snapshots(db)


@router.get("/summary", response_model=WeatherSummaryResponse)
async def summary(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    country: str = "",
    force_refresh: bool = False,
    db: AsyncSession = Depends(get_db),
) -> WeatherSummaryResponse:
    loc, weather, raw = await _load_weather(
        db, location_id, name, latitude, longitude, country, force_refresh
    )
    risks = [r.model_dump() for r in evaluate_weather_risks(weather)]
    advisories = [a.model_dump() for a in build_agriculture_advisories(weather)]

    ml_preview = None
    try:
        lab = await run_prediction_lab(db, loc, weather, raw)
        if lab.horizon_predictions:
            ml_preview = {
                "model_status": lab.model_status,
                "version": lab.active_temp_model_version,
                "next_24h": lab.horizon_predictions[0].model_dump(),
                "honest_assessment": lab.honest_assessment,
            }
    except Exception:
        ml_preview = None

    anomaly_preview = None
    try:
        anom = await calculate_climate_anomalies(db, loc, target_year=2025)
        anomaly_preview = {
            "target_year": anom.target_year,
            "baseline_period": anom.baseline_period,
            "annual_temp_anomaly_c": anom.annual_temp_anomaly_c,
            "summary": anom.summary,
        }
    except Exception:
        anomaly_preview = None

    return WeatherSummaryResponse(
        weather=weather,
        risks=risks,
        anomaly_preview=anomaly_preview,
        ml_preview=ml_preview,
        agriculture_advisories=advisories,
    )
