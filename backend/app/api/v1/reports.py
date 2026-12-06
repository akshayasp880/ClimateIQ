from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.database import get_db
from app.ml.prediction_service import run_prediction_lab
from app.models.location import Location
from app.models.operations import GeneratedReport
from app.models.user import User
from app.schemas.report import ReportCreateRequest, ReportOut
from app.services.climate_service import calculate_climate_anomalies
from app.services.location_service import resolve_location
from app.services.report_service import _to_report_out, generate_report, list_reports
from app.services.weather_service import get_weather_for_location

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def create_report(
    payload: ReportCreateRequest,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ReportOut:
    loc = await resolve_location(
        db,
        location_id=payload.location_id,
        name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )
    try:
        weather, raw = await get_weather_for_location(db, loc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc
    anomaly = None
    if payload.include_history:
        try:
            anomaly = await calculate_climate_anomalies(db, loc, target_year=2025)
        except Exception:
            anomaly = None
    ml_lab = None
    if payload.include_ml:
        try:
            ml_lab = await run_prediction_lab(db, loc, weather, raw)
        except Exception:
            ml_lab = None

    return await generate_report(
        db,
        loc,
        payload,
        weather,
        anomaly=anomaly,
        ml_lab=ml_lab,
        user_id=user.id if user else None,
    )


@router.get("", response_model=List[ReportOut])
async def get_reports(db: AsyncSession = Depends(get_db)) -> List[ReportOut]:
    return await list_reports(db)


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(report_id: str, db: AsyncSession = Depends(get_db)) -> ReportOut:
    rep = await db.scalar(select(GeneratedReport).where(GeneratedReport.id == report_id))
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    loc = await db.scalar(select(Location).where(Location.id == rep.location_id))
    return _to_report_out(rep, loc.name if loc else "Unknown")


@router.get("/{report_id}/download")
async def download_report(report_id: str, db: AsyncSession = Depends(get_db)) -> FileResponse:
    rep = await db.scalar(select(GeneratedReport).where(GeneratedReport.id == report_id))
    if rep is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    file_path = Path(rep.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Generated report file is missing.")
    media = "application/pdf" if rep.report_type == "pdf" else "text/csv; charset=utf-8"
    return FileResponse(path=str(file_path), filename=rep.filename, media_type=media)
