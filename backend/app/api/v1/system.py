from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.ml.prediction_service import _get_loaded_models
from app.models.operations import ApiFetchLog
from app.providers.imd import IMDProvider

router = APIRouter(tags=["System & Operations"])


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "climateiq-backend", "time": datetime.now(timezone.utc).isoformat()}


@router.get("/ready")
async def ready(db: AsyncSession = Depends(get_db)) -> dict:
    await db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@router.get("/api/v1/system/status")
async def system_status(db: AsyncSession = Depends(get_db)) -> dict:
    settings = get_settings()
    await db.execute(text("SELECT 1"))
    models = _get_loaded_models()
    imd = await IMDProvider().fetch_district_warnings("Pune")

    recent_logs = (
        await db.scalars(select(ApiFetchLog).order_by(desc(ApiFetchLog.fetched_at)).limit(5))
    ).all()
    total_fetches = await db.scalar(select(func.count(ApiFetchLog.id))) or 0

    return {
        "status": "operational",
        "database": "sqlite" if settings.is_sqlite else "postgresql",
        "ml_engine": {
            "status": "ready" if models.available else "untrained",
            "temp_model": models.metadata.get("temp_algorithm") if models.available else None,
            "rain_model": models.metadata.get("rain_algorithm") if models.available else None,
        },
        "climatebot_mode": (
            f"llm:{settings.llm_provider}"
            if settings.llm_provider not in ("none", "") and settings.llm_api_key
            else "grounded_tool_engine"
        ),
        "imd_feed_status": imd["status"],
        "total_upstream_fetches": total_fetches,
        "recent_fetches": [
            {
                "provider": l.provider,
                "category": l.endpoint_category,
                "status_code": l.status_code,
                "latency_ms": l.latency_ms,
                "fetched_at": l.fetched_at.isoformat(),
            }
            for l in recent_logs
        ],
    }
