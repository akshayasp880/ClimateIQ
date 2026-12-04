from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.api.v1.system import router as system_router
from app.config import get_settings
from app.database import AsyncSessionLocal, init_db
from app.jobs.scheduler import start_scheduler, stop_scheduler
from app.services.location_service import ensure_default_locations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await ensure_default_locations(db)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ClimateIQ API",
        version="1.0.0",
        description=(
            "AI-Powered Real-Time Weather Forecasting, Climate Intelligence, "
            "ML Forecast Correction & Risk Prediction Platform"
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(system_router)
    app.include_router(api_router)
    return app


app = create_app()
