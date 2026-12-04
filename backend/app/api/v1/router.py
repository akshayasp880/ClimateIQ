from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    alerts,
    auth,
    chat,
    climate,
    locations,
    predictions,
    reports,
    risks,
    weather,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(locations.router)
api_router.include_router(weather.router)
api_router.include_router(climate.router)
api_router.include_router(predictions.router)
api_router.include_router(risks.router)
api_router.include_router(alerts.router)
api_router.include_router(chat.router)
api_router.include_router(reports.router)
