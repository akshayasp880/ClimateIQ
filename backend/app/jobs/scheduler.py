from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.services.alert_service import sync_and_get_alerts
from app.services.location_service import ensure_default_locations
from app.services.weather_service import get_weather_for_location

logger = logging.getLogger("climateiq.scheduler")

_scheduler: AsyncIOScheduler | None = None


async def scheduled_weather_and_alert_sync() -> None:
    """Periodic job refreshing saved locations and evaluating alert rules."""
    async with AsyncSessionLocal() as db:
        try:
            locations = await ensure_default_locations(db)
            for loc in locations[:4]:
                weather, _ = await get_weather_for_location(db, loc, force_refresh=True)
                await sync_and_get_alerts(db, loc, weather)
        except Exception as exc:
            logger.warning("Scheduled sync encountered an error: %s", exc)


def start_scheduler() -> None:
    global _scheduler
    settings = get_settings()
    if not settings.scheduler_enabled or _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(
        scheduled_weather_and_alert_sync,
        "interval",
        minutes=settings.weather_sync_interval_minutes,
        id="weather_alert_sync",
        replace_existing=True,
    )
    _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
