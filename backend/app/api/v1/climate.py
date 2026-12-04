from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.climate import (
    ClimateAnomalyResponse,
    ClimateHistoryResponse,
    ClimateProjectionResponse,
    ClimateTrendsResponse,
)
from app.services.climate_service import (
    calculate_climate_anomalies,
    get_climate_projections,
    get_monthly_history,
    get_period_comparison,
)
from app.services.location_service import resolve_location

router = APIRouter(prefix="/climate", tags=["Climate Analytics"])


@router.get("/history", response_model=ClimateHistoryResponse)
async def history(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    year: int = Query(2025, ge=1950, le=2026),
    db: AsyncSession = Depends(get_db),
) -> ClimateHistoryResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        return await get_monthly_history(db, loc, year)
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Historical climate data unavailable: {exc}"
        ) from exc


@router.get("/trends", response_model=ClimateTrendsResponse)
async def trends(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    start_a: int = Query(2010, ge=1950, le=2025),
    end_a: int = Query(2015, ge=1950, le=2025),
    start_b: int = Query(2020, ge=1950, le=2026),
    end_b: int = Query(2025, ge=1950, le=2026),
    db: AsyncSession = Depends(get_db),
) -> ClimateTrendsResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        return await get_period_comparison(db, loc, start_a, end_a, start_b, end_b)
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Climate trend data unavailable: {exc}"
        ) from exc


@router.get("/anomalies", response_model=ClimateAnomalyResponse)
async def anomalies(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    year: int = Query(2025, ge=1991, le=2026),
    db: AsyncSession = Depends(get_db),
) -> ClimateAnomalyResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        return await calculate_climate_anomalies(db, loc, target_year=year)
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Anomaly calculation unavailable: {exc}"
        ) from exc


@router.get("/projections", response_model=ClimateProjectionResponse)
async def projections(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    start_year: int = Query(2025, ge=2020, le=2050),
    end_year: int = Query(2050, ge=2025, le=2050),
    db: AsyncSession = Depends(get_db),
) -> ClimateProjectionResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        return await get_climate_projections(db, loc, start_year=start_year, end_year=end_year)
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Climate projections unavailable: {exc}"
        ) from exc
