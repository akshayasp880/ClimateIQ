from __future__ import annotations

import time
from typing import Any, Dict, List

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.operations import ApiFetchLog
from app.providers.met_no import MetNoClient

_OPEN_METEO_COOLDOWN_SECONDS = 300.0
_open_meteo_cooldown_until = 0.0


class OpenMeteoClient:
    """Async HTTPX client for Open-Meteo Forecast, Geocoding, Archive, and Climate APIs."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def _log_fetch(
        self,
        db: AsyncSession | None,
        category: str,
        status_code: int,
        latency_ms: float,
        error_detail: str | None = None,
    ) -> None:
        if db is None:
            return
        try:
            db.add(
                ApiFetchLog(
                    provider="Open-Meteo",
                    endpoint_category=category,
                    status_code=status_code,
                    latency_ms=round(latency_ms, 2),
                    error_detail=error_detail,
                )
            )
            await db.flush()
        except Exception:
            pass

    async def _get_json(
        self,
        url: str,
        params: Dict[str, Any],
        category: str,
        timeout: float = 15.0,
        db: AsyncSession | None = None,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                resp = await client.get(url, params=params)
                elapsed = (time.perf_counter() - started) * 1000.0
                await self._log_fetch(
                    db,
                    category,
                    resp.status_code,
                    elapsed,
                    None if resp.is_success else resp.text[:300],
                )
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError:
                raise
            except Exception as exc:
                elapsed = (time.perf_counter() - started) * 1000.0
                await self._log_fetch(db, category, 503, elapsed, str(exc)[:300])
                raise

    async def geocode(
        self, query: str, count: int = 8, db: AsyncSession | None = None
    ) -> List[Dict[str, Any]]:
        data = await self._get_json(
            self.settings.open_meteo_geocoding_url,
            {"name": query, "count": count, "language": "en", "format": "json"},
            category="geocoding",
            timeout=10.0,
            db=db,
        )
        return data.get("results") or []

    async def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        forecast_days: int = 7,
        past_days: int = 1,
        db: AsyncSession | None = None,
    ) -> Dict[str, Any]:
        global _open_meteo_cooldown_until
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": "auto",
            "forecast_days": forecast_days + (1 if past_days > 0 else 0),
            "past_days": past_days,
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,"
                "precipitation,weather_code,wind_speed_10m,wind_direction_10m,"
                "surface_pressure,cloud_cover"
            ),
            "hourly": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "precipitation_probability,precipitation,weather_code,"
                "wind_speed_10m,visibility,surface_pressure,cloud_cover"
            ),
            "daily": (
                "temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                "precipitation_sum,weather_code,uv_index_max,sunrise,sunset,wind_speed_10m_max"
            ),
        }
        now_mono = time.monotonic()
        if now_mono >= _open_meteo_cooldown_until:
            try:
                return await self._get_json(
                    self.settings.open_meteo_forecast_url,
                    params,
                    category="forecast",
                    timeout=15.0,
                    db=db,
                )
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:
                    _open_meteo_cooldown_until = time.monotonic() + _OPEN_METEO_COOLDOWN_SECONDS
                return await MetNoClient().fetch_forecast(latitude, longitude, db=db)
            except Exception:
                return await MetNoClient().fetch_forecast(latitude, longitude, db=db)
        return await MetNoClient().fetch_forecast(latitude, longitude, db=db)

    async def fetch_archive_daily(
        self,
        latitude: float,
        longitude: float,
        start_date: str,
        end_date: str,
        db: AsyncSession | None = None,
    ) -> Dict[str, Any]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
        }
        return await self._get_json(
            self.settings.open_meteo_archive_url,
            params,
            category="historical_archive",
            timeout=30.0,
            db=db,
        )

    async def fetch_climate_projections(
        self,
        latitude: float,
        longitude: float,
        start_date: str = "2025-01-01",
        end_date: str = "2050-12-31",
        models: List[str] | None = None,
        db: AsyncSession | None = None,
    ) -> Dict[str, Any]:
        chosen = models or ["EC_Earth3P_HR", "MRI_AGCM3_2_S", "CMCC_CM2_VHR4"]
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "models": ",".join(chosen),
            "daily": "temperature_2m_mean,precipitation_sum",
        }
        return await self._get_json(
            self.settings.open_meteo_climate_url,
            params,
            category="climate_projections",
            timeout=35.0,
            db=db,
        )
