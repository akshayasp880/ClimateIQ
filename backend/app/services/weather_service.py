from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.location import Location
from app.models.weather import ForecastRun, ForecastValue
from app.providers.open_meteo import OpenMeteoClient
from app.schemas.weather import (
    CurrentWeatherBlock,
    DailyWeatherBlock,
    HourlyWeatherBlock,
    MapCitySnapshot,
    NormalizedWeatherResponse,
    WeatherCompareItem,
    WeatherCompareResponse,
)
from app.services.location_service import ensure_default_locations, resolve_location

_FORECAST_LOCKS: Dict[tuple[float, float], asyncio.Lock] = {}


def _coord_lock(latitude: float, longitude: float) -> asyncio.Lock:
    key = (round(latitude, 3), round(longitude, 3))
    lock = _FORECAST_LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _FORECAST_LOCKS[key] = lock
    return lock


def _parse_iso_dt(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _normalize_payload(
    loc: Location,
    raw: Dict[str, Any],
    fetched_at: datetime,
    is_stale: bool = False,
    stale_reason: str | None = None,
) -> NormalizedWeatherResponse:
    cur = raw.get("current", {})
    hourly = raw.get("hourly", {})
    daily = raw.get("daily", {})

    # Align daily array to start from the current local date (skipping past_days offset)
    cur_date = str(cur.get("time", ""))[:10]
    daily_times = [str(t) for t in (daily.get("time") or [])]
    d_offset = 0
    if cur_date:
        for idx, dt_str in enumerate(daily_times):
            if dt_str >= cur_date:
                d_offset = idx
                break

    return NormalizedWeatherResponse(
        location_id=loc.id,
        location_name=loc.name,
        country=loc.country,
        latitude=float(raw.get("latitude", loc.latitude)),
        longitude=float(raw.get("longitude", loc.longitude)),
        timezone=str(raw.get("timezone", loc.timezone or "UTC")),
        utc_offset_seconds=int(raw.get("utc_offset_seconds", 0)),
        current=CurrentWeatherBlock(
            time=str(cur.get("time", "")),
            temperature_2m=float(cur.get("temperature_2m", 0.0)),
            relative_humidity_2m=float(cur.get("relative_humidity_2m", 0.0)),
            apparent_temperature=float(cur.get("apparent_temperature", cur.get("temperature_2m", 0.0))),
            is_day=int(cur.get("is_day", 1)),
            precipitation=float(cur.get("precipitation", 0.0)),
            weather_code=int(cur.get("weather_code", 0)),
            wind_speed_10m=float(cur.get("wind_speed_10m", 0.0)),
            wind_direction_10m=float(cur.get("wind_direction_10m", 0.0)),
            surface_pressure=float(cur.get("surface_pressure", 1013.0)),
        ),
        hourly=HourlyWeatherBlock(
            time=[str(t) for t in (hourly.get("time") or [])],
            temperature_2m=[float(v or 0.0) for v in (hourly.get("temperature_2m") or [])],
            relative_humidity_2m=[
                float(v or 0.0) for v in (hourly.get("relative_humidity_2m") or [])
            ],
            apparent_temperature=[
                float(v or 0.0) for v in (hourly.get("apparent_temperature") or [])
            ],
            precipitation_probability=[
                float(v or 0.0) for v in (hourly.get("precipitation_probability") or [])
            ],
            precipitation=[float(v or 0.0) for v in (hourly.get("precipitation") or [])],
            weather_code=[int(v or 0) for v in (hourly.get("weather_code") or [])],
            wind_speed_10m=[float(v or 0.0) for v in (hourly.get("wind_speed_10m") or [])],
            visibility=[float(v or 10000.0) for v in (hourly.get("visibility") or [])],
        ),
        daily=DailyWeatherBlock(
            time=[str(t) for t in (daily.get("time") or [])[d_offset : d_offset + 7]],
            temperature_2m_max=[
                float(v or 0.0) for v in (daily.get("temperature_2m_max") or [])[d_offset : d_offset + 7]
            ],
            temperature_2m_min=[
                float(v or 0.0) for v in (daily.get("temperature_2m_min") or [])[d_offset : d_offset + 7]
            ],
            precipitation_probability_max=[
                float(v or 0.0)
                for v in (daily.get("precipitation_probability_max") or [])[d_offset : d_offset + 7]
            ],
            precipitation_sum=[
                float(v or 0.0) for v in (daily.get("precipitation_sum") or [])[d_offset : d_offset + 7]
            ],
            weather_code=[
                int(v or 0) for v in (daily.get("weather_code") or [])[d_offset : d_offset + 7]
            ],
            uv_index_max=[
                float(v or 0.0) for v in (daily.get("uv_index_max") or [])[d_offset : d_offset + 7]
            ],
            sunrise=[str(t) for t in (daily.get("sunrise") or [])[d_offset : d_offset + 7]],
            sunset=[str(t) for t in (daily.get("sunset") or [])[d_offset : d_offset + 7]],
            wind_speed_10m_max=[
                float(v or 0.0) for v in (daily.get("wind_speed_10m_max") or [])[d_offset : d_offset + 7]
            ],
        ),
        source=str(raw.get("_source_label") or "Open-Meteo Forecast API"),
        data_kind="forecast_and_current",
        fetched_at=fetched_at,
        is_stale=is_stale,
        stale_reason=stale_reason,
    )


async def get_weather_for_location(
    db: AsyncSession,
    location: Location,
    *,
    force_refresh: bool = False,
) -> tuple[NormalizedWeatherResponse, Dict[str, Any]]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ttl_cutoff = now - timedelta(seconds=settings.forecast_cache_ttl_seconds)

    latest_run = await db.scalar(
        select(ForecastRun)
        .where(ForecastRun.location_id == location.id)
        .order_by(desc(ForecastRun.fetched_at))
        .limit(1)
    )

    if not force_refresh and latest_run is not None:
        fetched = latest_run.fetched_at
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        if fetched >= ttl_cutoff and latest_run.raw_payload:
            return _normalize_payload(location, latest_run.raw_payload, fetched), latest_run.raw_payload

    lock = _coord_lock(location.latitude, location.longitude)
    async with lock:
        if not force_refresh:
            latest_run = await db.scalar(
                select(ForecastRun)
                .where(ForecastRun.location_id == location.id)
                .order_by(desc(ForecastRun.fetched_at))
                .limit(1)
            )
            if latest_run is not None and latest_run.raw_payload:
                fetched = latest_run.fetched_at
                if fetched.tzinfo is None:
                    fetched = fetched.replace(tzinfo=timezone.utc)
                if fetched >= ttl_cutoff:
                    return _normalize_payload(location, latest_run.raw_payload, fetched), latest_run.raw_payload

        client = OpenMeteoClient()
        try:
            raw = await client.fetch_forecast(
                location.latitude,
                location.longitude,
                forecast_days=7,
                past_days=1,
                db=db,
            )
            tz = str(raw.get("timezone", location.timezone or "UTC"))
            if location.timezone in ("", "UTC", "auto") and tz:
                location.timezone = tz

            run = ForecastRun(
                location_id=location.id,
                provider=str(raw.get("_provider_name") or "Open-Meteo"),
                model_name="best_match" if not raw.get("_provider_name") else "locationforecast_2.0",
                issued_at=now,
                fetched_at=now,
                timezone=tz,
                raw_payload=raw,
            )
            db.add(run)
            await db.flush()

            hourly = raw.get("hourly", {})
            times = hourly.get("time") or []
            temps = hourly.get("temperature_2m") or []
            probs = hourly.get("precipitation_probability") or []
            precips = hourly.get("precipitation") or []
            hums = hourly.get("relative_humidity_2m") or []
            winds = hourly.get("wind_speed_10m") or []
            seen_times: set[str] = set()
            for idx, t_str in enumerate(times[:72]):
                if t_str in seen_times:
                    continue
                seen_times.add(t_str)
                db.add(
                    ForecastValue(
                        forecast_run_id=run.id,
                        valid_time=_parse_iso_dt(str(t_str)),
                        temperature=float(temps[idx] if idx < len(temps) and temps[idx] is not None else 0.0),
                        precipitation_probability=float(
                            probs[idx] if idx < len(probs) and probs[idx] is not None else 0.0
                        ),
                        precipitation=float(
                            precips[idx] if idx < len(precips) and precips[idx] is not None else 0.0
                        ),
                        humidity=float(hums[idx] if idx < len(hums) and hums[idx] is not None else 0.0),
                        wind_speed=float(winds[idx] if idx < len(winds) and winds[idx] is not None else 0.0),
                    )
                )
            await db.commit()
            return _normalize_payload(location, raw, now), raw
        except Exception as exc:
            await db.rollback()
            if latest_run is not None and latest_run.raw_payload:
                fetched = latest_run.fetched_at
                if fetched.tzinfo is None:
                    fetched = fetched.replace(tzinfo=timezone.utc)
                return (
                    _normalize_payload(
                        location,
                        latest_run.raw_payload,
                        fetched,
                        is_stale=True,
                        stale_reason=(
                            f"Live forecast fetch failed ({type(exc).__name__}); "
                            f"serving last cached forecast from {fetched.isoformat()}."
                        ),
                    ),
                    latest_run.raw_payload,
                )
            raise


async def compare_locations_weather(
    db: AsyncSession, names: List[str]
) -> WeatherCompareResponse:
    items: List[WeatherCompareItem] = []
    resolved: List[Location] = []
    for city in names[:4]:
        loc = await resolve_location(db, name=city)
        if not any(existing.id == loc.id for existing in resolved):
            resolved.append(loc)

    for loc in resolved:
        weather, _ = await get_weather_for_location(db, loc)
        items.append(
            WeatherCompareItem(
                location_name=loc.name,
                country=loc.country,
                latitude=loc.latitude,
                longitude=loc.longitude,
                timezone=weather.timezone,
                temperature_c=weather.current.temperature_2m,
                feels_like_c=weather.current.apparent_temperature,
                humidity_percent=weather.current.relative_humidity_2m,
                rain_probability_today=(
                    weather.daily.precipitation_probability_max[0]
                    if weather.daily.precipitation_probability_max
                    else 0.0
                ),
                precipitation_today_mm=(
                    weather.daily.precipitation_sum[0]
                    if weather.daily.precipitation_sum
                    else 0.0
                ),
                wind_speed_kmh=weather.current.wind_speed_10m,
                weather_code=weather.current.weather_code,
                timestamp=weather.current.time,
                source=weather.source,
                is_stale=weather.is_stale,
            )
        )
    return WeatherCompareResponse(
        locations=items,
        compared_at=datetime.now(timezone.utc),
    )


async def get_map_city_snapshots(db: AsyncSession) -> List[MapCitySnapshot]:
    locs = await ensure_default_locations(db)
    snapshots: List[MapCitySnapshot] = []
    for loc in locs[:8]:
        try:
            weather, _ = await get_weather_for_location(db, loc)
            max_temp = max(weather.daily.temperature_2m_max[:2] or [weather.current.temperature_2m])
            max_rain = max(weather.daily.precipitation_sum[:2] or [weather.current.precipitation])
            max_wind = max(weather.daily.wind_speed_10m_max[:2] or [weather.current.wind_speed_10m])
            risk_level = "Low"
            if max_temp >= 40 or max_rain >= 50 or max_wind >= 60:
                risk_level = "High"
            elif max_temp >= 32 or max_rain >= 20 or max_wind >= 35:
                risk_level = "Moderate"
            snapshots.append(
                MapCitySnapshot(
                    location_id=loc.id,
                    name=loc.name,
                    country=loc.country,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    temperature_c=weather.current.temperature_2m,
                    precipitation_mm=weather.current.precipitation,
                    rain_probability=(
                        weather.daily.precipitation_probability_max[0]
                        if weather.daily.precipitation_probability_max
                        else 0.0
                    ),
                    wind_speed_kmh=weather.current.wind_speed_10m,
                    humidity_percent=weather.current.relative_humidity_2m,
                    weather_code=weather.current.weather_code,
                    highest_risk_level=risk_level,
                    updated_at=weather.current.time,
                )
            )
        except Exception:
            continue
    return snapshots
