from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from pydantic import BaseModel, Field


class CurrentWeatherBlock(BaseModel):
    time: str
    temperature_2m: float
    relative_humidity_2m: float
    apparent_temperature: float
    is_day: int
    precipitation: float
    weather_code: int
    wind_speed_10m: float
    wind_direction_10m: float
    surface_pressure: float


class HourlyWeatherBlock(BaseModel):
    time: List[str]
    temperature_2m: List[float]
    relative_humidity_2m: List[float]
    apparent_temperature: List[float]
    precipitation_probability: List[float]
    precipitation: List[float]
    weather_code: List[int]
    wind_speed_10m: List[float]
    visibility: List[float]


class DailyWeatherBlock(BaseModel):
    time: List[str]
    temperature_2m_max: List[float]
    temperature_2m_min: List[float]
    precipitation_probability_max: List[float]
    precipitation_sum: List[float]
    weather_code: List[int]
    uv_index_max: List[float]
    sunrise: List[str]
    sunset: List[str]
    wind_speed_10m_max: List[float]


class NormalizedWeatherResponse(BaseModel):
    location_id: str | None = None
    location_name: str
    country: str = ""
    latitude: float
    longitude: float
    timezone: str
    utc_offset_seconds: int
    current: CurrentWeatherBlock
    hourly: HourlyWeatherBlock
    daily: DailyWeatherBlock
    source: str = "Open-Meteo Forecast API"
    data_kind: str = "forecast_and_current"
    fetched_at: datetime
    is_stale: bool = False
    stale_reason: str | None = None


class WeatherCompareItem(BaseModel):
    location_name: str
    country: str
    latitude: float
    longitude: float
    timezone: str
    temperature_c: float
    feels_like_c: float
    humidity_percent: float
    rain_probability_today: float
    precipitation_today_mm: float
    wind_speed_kmh: float
    weather_code: int
    timestamp: str
    source: str
    is_stale: bool = False


class WeatherCompareResponse(BaseModel):
    locations: List[WeatherCompareItem]
    compared_at: datetime


class MapCitySnapshot(BaseModel):
    location_id: str
    name: str
    country: str
    latitude: float
    longitude: float
    temperature_c: float
    precipitation_mm: float
    rain_probability: float
    wind_speed_kmh: float
    humidity_percent: float
    weather_code: int
    highest_risk_level: str
    updated_at: str


class WeatherSummaryResponse(BaseModel):
    weather: NormalizedWeatherResponse
    risks: List[Dict[str, Any]]
    anomaly_preview: Dict[str, Any] | None = None
    ml_preview: Dict[str, Any] | None = None
    agriculture_advisories: List[Dict[str, Any]] = Field(default_factory=list)
