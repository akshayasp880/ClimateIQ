from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.risk import RiskAssessment
from app.schemas.risk import AgricultureAdvisoryItem, RiskMonitorResponse
from app.services.location_service import resolve_location
from app.services.risk_service import assess_and_record_risks, build_agriculture_advisories
from app.services.weather_service import get_weather_for_location

router = APIRouter(prefix="/risks", tags=["Risks & Advisories"])


@router.get("/current", response_model=RiskMonitorResponse)
async def current_risks(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> RiskMonitorResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        weather, _ = await get_weather_for_location(db, loc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc
    return await assess_and_record_risks(db, loc, weather)


@router.get("/forecast", response_model=RiskMonitorResponse)
async def forecast_risks(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> RiskMonitorResponse:
    return await current_risks(
        location_id=location_id, name=name, latitude=latitude, longitude=longitude, db=db
    )


@router.get("/agriculture", response_model=List[AgricultureAdvisoryItem])
async def agriculture(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> List[AgricultureAdvisoryItem]:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        weather, _ = await get_weather_for_location(db, loc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc
    return build_agriculture_advisories(weather)


@router.get("/history")
async def risk_history(
    location_id: str | None = None,
    name: str | None = None,
    limit: int = Query(30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> List[dict]:
    loc = await resolve_location(db, location_id=location_id, name=name)
    rows = (
        await db.scalars(
            select(RiskAssessment)
            .where(RiskAssessment.location_id == loc.id)
            .order_by(desc(RiskAssessment.created_at))
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": r.id,
            "location": loc.name,
            "category": r.risk_category,
            "level": r.risk_level,
            "value": r.value_display,
            "reasons": r.reasons_json,
            "action": r.recommended_action,
            "source_type": r.source_type,
            "ruleset_version": r.ruleset_version,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/explanations")
async def explanations() -> dict:
    return {
        "ruleset_version": "rules-v1.0",
        "source_type": "internal_estimate",
        "disclaimer": (
            "ClimateIQ risk assessments use transparent weather-threshold rules over Open-Meteo "
            "48-hour forecasts and are distinct from official IMD government warnings."
        ),
        "thresholds": [
            {"category": "Heat stress", "low": "< 32°C", "moderate": "32 - 39.9°C", "high": ">= 40°C"},
            {"category": "Heavy rainfall", "low": "< 20 mm", "moderate": "20 - 49.9 mm", "high": ">= 50 mm"},
            {"category": "Strong winds", "low": "< 35 km/h", "moderate": "35 - 59.9 km/h", "high": ">= 60 km/h"},
            {"category": "UV solar exposure", "low": "< 5", "moderate": "5 - 7.9", "high": ">= 8"},
        ],
    }
