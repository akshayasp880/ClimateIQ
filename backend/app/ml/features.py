from __future__ import annotations

import math
from datetime import datetime
from typing import Dict, List

FEATURE_COLUMNS: List[str] = [
    "api_temp",
    "api_humidity",
    "api_pressure",
    "api_cloud_cover",
    "api_wind_speed",
    "api_precip",
    "horizon_hours",
    "hour_sin",
    "hour_cos",
    "doy_sin",
    "doy_cos",
    "latitude",
    "longitude",
    "temp_diurnal_proxy",
]

FEATURE_LABELS: Dict[str, str] = {
    "api_temp": "API forecast temp",
    "api_humidity": "Relative humidity",
    "api_pressure": "Surface pressure",
    "api_cloud_cover": "Cloud cover",
    "api_wind_speed": "Wind speed",
    "api_precip": "Forecast rain",
    "horizon_hours": "Lead time (h)",
    "hour_sin": "Diurnal cycle (sin)",
    "hour_cos": "Diurnal cycle (cos)",
    "doy_sin": "Seasonal cycle (sin)",
    "doy_cos": "Seasonal cycle (cos)",
    "latitude": "Latitude",
    "longitude": "Longitude",
    "temp_diurnal_proxy": "Diurnal temp deviation",
}


def build_feature_row(
    *,
    timestamp_iso: str,
    api_temp: float,
    api_humidity: float,
    api_pressure: float,
    api_cloud_cover: float,
    api_wind_speed: float,
    api_precip: float,
    horizon_hours: int,
    latitude: float,
    longitude: float,
    rolling_24h_mean_temp: float,
) -> Dict[str, float]:
    dt = datetime.fromisoformat(timestamp_iso[:19])
    hour_angle = 2.0 * math.pi * (dt.hour / 24.0)
    doy = dt.timetuple().tm_yday
    doy_angle = 2.0 * math.pi * (doy / 365.25)
    return {
        "api_temp": float(api_temp),
        "api_humidity": float(api_humidity),
        "api_pressure": float(api_pressure),
        "api_cloud_cover": float(api_cloud_cover),
        "api_wind_speed": float(api_wind_speed),
        "api_precip": float(api_precip),
        "horizon_hours": float(horizon_hours),
        "hour_sin": math.sin(hour_angle),
        "hour_cos": math.cos(hour_angle),
        "doy_sin": math.sin(doy_angle),
        "doy_cos": math.cos(doy_angle),
        "latitude": float(latitude),
        "longitude": float(longitude),
        "temp_diurnal_proxy": float(api_temp - rolling_24h_mean_temp),
    }
