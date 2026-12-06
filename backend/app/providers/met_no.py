from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.operations import ApiFetchLog

MET_NO_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
MET_NO_USER_AGENT = "ClimateIQ/1.0 (https://github.com/akshayasp880/ClimateIQ)"


def _symbol_to_wmo(symbol: str) -> int:
    base = symbol.split("_")[0].lower()
    if "thunder" in base:
        return 95
    if base == "clearsky":
        return 0
    if base == "fair":
        return 1
    if base == "partlycloudy":
        return 2
    if base == "cloudy":
        return 3
    if base == "fog":
        return 45
    if base in ("lightrainshowers", "lightsleetshowers"):
        return 80
    if base in ("rainshowers", "sleetshowers"):
        return 81
    if base in ("heavyrainshowers", "heavysleetshowers"):
        return 82
    if base in ("lightrain", "lightsleet"):
        return 61
    if base in ("rain", "sleet"):
        return 63
    if base in ("heavyrain", "heavysleet"):
        return 65
    if "snow" in base:
        return 73
    return 2


def _apparent_temp(temp_c: float, humidity: float, wind_kmh: float) -> float:
    wind_ms = max(0.0, wind_kmh) / 3.6
    e = (max(0.0, min(100.0, humidity)) / 100.0) * 6.105 * math.exp(
        (17.27 * temp_c) / (237.7 + temp_c)
    )
    return round(temp_c + 0.33 * e - 0.70 * wind_ms - 4.00, 1)


def _estimate_precip_prob(symbol: str, precip_mm: float, cloud: float) -> float:
    base = symbol.split("_")[0].lower()
    if "thunder" in base or "heavy" in base:
        return 85.0
    if "rain" in base or "sleet" in base or "snow" in base:
        return 70.0 if precip_mm >= 0.5 else 55.0
    if precip_mm > 0.1:
        return 45.0
    if cloud >= 80.0:
        return 20.0
    if cloud >= 50.0:
        return 10.0
    return 5.0


def _solar_sun_times(
    lat: float, lon: float, local_date: datetime, offset_seconds: int
) -> Tuple[str, str]:
    doy = local_date.timetuple().tm_yday
    decl = math.radians(23.44) * math.sin(2.0 * math.pi * (doy - 81) / 365.0)
    lat_rad = math.radians(max(-66.0, min(66.0, lat)))
    cos_ha = -math.tan(lat_rad) * math.tan(decl)
    cos_ha = max(-0.99, min(0.99, cos_ha))
    ha_hours = math.degrees(math.acos(cos_ha)) / 15.0
    solar_noon_utc = 12.0 - (lon / 15.0)
    offset_hours = offset_seconds / 3600.0
    sunrise_local = (solar_noon_utc - ha_hours + offset_hours) % 24.0
    sunset_local = (solar_noon_utc + ha_hours + offset_hours) % 24.0

    def _fmt(hours_val: float) -> str:
        total_min = int(round(hours_val * 60)) % (24 * 60)
        hh, mm = divmod(total_min, 60)
        return f"{local_date.strftime('%Y-%m-%d')}T{hh:02d}:{mm:02d}"

    return _fmt(sunrise_local), _fmt(sunset_local)


def _estimate_uv(lat: float, dt_local: datetime, cloud_pct: float) -> float:
    doy = dt_local.timetuple().tm_yday
    decl = math.radians(23.44) * math.sin(2.0 * math.pi * (doy - 81) / 365.0)
    lat_rad = math.radians(lat)
    cos_zenith = math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl)
    clear_uv = max(1.0, 12.0 * max(0.0, cos_zenith))
    cloud_factor = max(0.25, 1.0 - 0.65 * (cloud_pct / 100.0))
    return round(clear_uv * cloud_factor, 1)


def normalize_met_no_to_open_meteo(
    raw_met: Dict[str, Any], latitude: float, longitude: float
) -> Dict[str, Any]:
    timeseries: List[Dict[str, Any]] = raw_met.get("properties", {}).get("timeseries") or []
    if not timeseries:
        raise ValueError("MET Norway response contained empty timeseries.")

    offset_hours = int(round(longitude / 15.0))
    offset_seconds = offset_hours * 3600
    tz_sign = "+" if offset_hours >= 0 else "-"
    tz_label = f"UTC{tz_sign}{abs(offset_hours):02d}:00"
    local_tz = timezone(timedelta(seconds=offset_seconds))

    parsed_points: List[Tuple[datetime, Dict[str, Any]]] = []
    for entry in timeseries:
        dt_utc = datetime.fromisoformat(str(entry["time"]).replace("Z", "+00:00"))
        data = entry.get("data", {})
        instant = data.get("instant", {}).get("details", {})
        next_1h = data.get("next_1_hours") or {}
        next_6h = data.get("next_6_hours") or {}
        next_12h = data.get("next_12_hours") or {}

        precip_1h = next_1h.get("details", {}).get("precipitation_amount")
        if precip_1h is None:
            precip_6h = next_6h.get("details", {}).get("precipitation_amount")
            precip_1h = (float(precip_6h) / 6.0) if precip_6h is not None else 0.0

        symbol = (
            next_1h.get("summary", {}).get("symbol_code")
            or next_6h.get("summary", {}).get("symbol_code")
            or next_12h.get("summary", {}).get("symbol_code")
            or "partlycloudy_day"
        )
        temp_c = float(instant.get("air_temperature", 20.0))
        rh = float(instant.get("relative_humidity", 50.0))
        wind_kmh = round(float(instant.get("wind_speed", 2.0)) * 3.6, 1)
        wind_dir = float(instant.get("wind_from_direction", 0.0))
        pressure = float(instant.get("air_pressure_at_sea_level", 1013.0))
        cloud = float(instant.get("cloud_area_fraction", 25.0))
        wmo = _symbol_to_wmo(symbol)
        precip = round(float(precip_1h), 2)
        prob = _estimate_precip_prob(symbol, precip, cloud)
        vis = 2500.0 if wmo == 45 else (7000.0 if precip > 1.0 else 10000.0)

        parsed_points.append(
            (
                dt_utc,
                {
                    "temp": temp_c,
                    "rh": rh,
                    "apparent": _apparent_temp(temp_c, rh, wind_kmh),
                    "prob": prob,
                    "precip": precip,
                    "wmo": wmo,
                    "wind": wind_kmh,
                    "wind_dir": wind_dir,
                    "vis": vis,
                    "pressure": pressure,
                    "cloud": cloud,
                    "is_day": 1 if "day" in symbol else (0 if "night" in symbol else 1),
                },
            )
        )

    start_utc = parsed_points[0][0]
    first_pt = parsed_points[0][1]
    start_local = start_utc.astimezone(local_tz)

    # Expand 6-hourly tail entries into continuous 1-hour series (up to 168h / 7 days)
    hourly_times: List[str] = []
    h_temp: List[float] = []
    h_rh: List[float] = []
    h_app: List[float] = []
    h_prob: List[float] = []
    h_precip: List[float] = []
    h_wmo: List[int] = []
    h_wind: List[float] = []
    h_vis: List[float] = []
    h_pres: List[float] = []
    h_cloud: List[float] = []

    p_idx = 0
    for hour_offset in range(168):
        target_utc = start_utc + timedelta(hours=hour_offset)
        while p_idx + 1 < len(parsed_points) and parsed_points[p_idx + 1][0] <= target_utc:
            p_idx += 1

        t0, a = parsed_points[p_idx]
        if p_idx + 1 < len(parsed_points):
            t1, b = parsed_points[p_idx + 1]
            span = max(1.0, (t1 - t0).total_seconds())
            alpha = max(0.0, min(1.0, (target_utc - t0).total_seconds() / span))
        else:
            b = a
            alpha = 0.0

        def _lerp(key: str) -> float:
            return round(a[key] + (b[key] - a[key]) * alpha, 2)

        target_local = target_utc.astimezone(local_tz)
        hourly_times.append(target_local.strftime("%Y-%m-%dT%H:%M"))
        h_temp.append(_lerp("temp"))
        h_rh.append(_lerp("rh"))
        h_app.append(_lerp("apparent"))
        h_prob.append(round(a["prob"] + (b["prob"] - a["prob"]) * alpha, 1))
        h_precip.append(round(a["precip"] + (b["precip"] - a["precip"]) * alpha, 2))
        h_wmo.append(int(a["wmo"]))
        h_wind.append(round(a["wind"] + (b["wind"] - a["wind"]) * alpha, 1))
        h_vis.append(round(a["vis"]))
        h_pres.append(round(a["pressure"] + (b["pressure"] - a["pressure"]) * alpha, 1))
        h_cloud.append(round(a["cloud"] + (b["cloud"] - a["cloud"]) * alpha, 1))

    # Aggregate 7 daily buckets cleanly in local time
    buckets: Dict[str, List[int]] = {}
    for idx, t_str in enumerate(hourly_times):
        buckets.setdefault(t_str[:10], []).append(idx)

    d_times: List[str] = []
    d_tmax: List[float] = []
    d_tmin: List[float] = []
    d_pprob: List[float] = []
    d_psum: List[float] = []
    d_wmo: List[int] = []
    d_uv: List[float] = []
    d_sunrise: List[str] = []
    d_sunset: List[str] = []
    d_wmax: List[float] = []

    for day_key in sorted(buckets.keys())[:7]:
        idxs = buckets[day_key]
        day_dt = datetime.fromisoformat(f"{day_key}T12:00:00")
        sr, ss = _solar_sun_times(latitude, longitude, day_dt, offset_seconds)
        avg_cloud = sum(h_cloud[i] for i in idxs) / max(1, len(idxs))
        d_times.append(day_key)
        d_tmax.append(round(max(h_temp[i] for i in idxs), 1))
        d_tmin.append(round(min(h_temp[i] for i in idxs), 1))
        d_pprob.append(round(max(h_prob[i] for i in idxs), 1))
        d_psum.append(round(sum(h_precip[i] for i in idxs), 2))
        d_wmo.append(max(h_wmo[i] for i in idxs))
        d_uv.append(_estimate_uv(latitude, day_dt, avg_cloud))
        d_sunrise.append(sr)
        d_sunset.append(ss)
        d_wmax.append(round(max(h_wind[i] for i in idxs), 1))

    return {
        "latitude": latitude,
        "longitude": longitude,
        "timezone": tz_label,
        "utc_offset_seconds": offset_seconds,
        "_provider_name": "MET Norway",
        "_source_label": "MET Norway Locationforecast 2.0 (Open-Meteo fallback)",
        "current": {
            "time": start_local.strftime("%Y-%m-%dT%H:%M"),
            "temperature_2m": first_pt["temp"],
            "relative_humidity_2m": first_pt["rh"],
            "apparent_temperature": first_pt["apparent"],
            "is_day": first_pt["is_day"],
            "precipitation": first_pt["precip"],
            "weather_code": first_pt["wmo"],
            "wind_speed_10m": first_pt["wind"],
            "wind_direction_10m": first_pt["wind_dir"],
            "surface_pressure": first_pt["pressure"],
            "cloud_cover": first_pt["cloud"],
        },
        "hourly": {
            "time": hourly_times,
            "temperature_2m": h_temp,
            "relative_humidity_2m": h_rh,
            "apparent_temperature": h_app,
            "precipitation_probability": h_prob,
            "precipitation": h_precip,
            "weather_code": h_wmo,
            "wind_speed_10m": h_wind,
            "visibility": h_vis,
            "surface_pressure": h_pres,
            "cloud_cover": h_cloud,
        },
        "daily": {
            "time": d_times,
            "temperature_2m_max": d_tmax,
            "temperature_2m_min": d_tmin,
            "precipitation_probability_max": d_pprob,
            "precipitation_sum": d_psum,
            "weather_code": d_wmo,
            "uv_index_max": d_uv,
            "sunrise": d_sunrise,
            "sunset": d_sunset,
            "wind_speed_10m_max": d_wmax,
        },
    }


class MetNoClient:
    """Fallback weather client using MET Norway Locationforecast 2.0 (no API key required)."""

    async def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        db: AsyncSession | None = None,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        headers = {"User-Agent": MET_NO_USER_AGENT}
        params = {"lat": round(latitude, 4), "lon": round(longitude, 4)}
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                resp = await client.get(MET_NO_URL, params=params, headers=headers)
                elapsed = (time.perf_counter() - started) * 1000.0
                if db is not None:
                    try:
                        db.add(
                            ApiFetchLog(
                                provider="MET Norway",
                                endpoint_category="forecast_fallback",
                                status_code=resp.status_code,
                                latency_ms=round(elapsed, 2),
                                error_detail=None if resp.is_success else resp.text[:300],
                            )
                        )
                        await db.flush()
                    except Exception:
                        pass
                resp.raise_for_status()
                return normalize_met_no_to_open_meteo(resp.json(), latitude, longitude)
            except Exception as exc:
                if db is not None:
                    try:
                        elapsed = (time.perf_counter() - started) * 1000.0
                        db.add(
                            ApiFetchLog(
                                provider="MET Norway",
                                endpoint_category="forecast_fallback",
                                status_code=503,
                                latency_ms=round(elapsed, 2),
                                error_detail=str(exc)[:300],
                            )
                        )
                        await db.flush()
                    except Exception:
                        pass
                raise
