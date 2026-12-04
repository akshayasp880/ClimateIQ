from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.weather import (
    CurrentWeatherBlock,
    DailyWeatherBlock,
    HourlyWeatherBlock,
    NormalizedWeatherResponse,
)
from app.services.risk_service import build_agriculture_advisories, evaluate_weather_risks


def _sample_weather(max_temp: float, rain_mm: float, wind_kmh: float, code: int = 0) -> NormalizedWeatherResponse:
    return NormalizedWeatherResponse(
        location_id="loc-1",
        location_name="Pune",
        country="India",
        latitude=18.52,
        longitude=73.85,
        timezone="Asia/Kolkata",
        utc_offset_seconds=19800,
        current=CurrentWeatherBlock(
            time="2026-12-01T12:00",
            temperature_2m=max_temp - 2,
            relative_humidity_2m=68,
            apparent_temperature=max_temp,
            is_day=1,
            precipitation=0.0,
            weather_code=code,
            wind_speed_10m=wind_kmh / 2,
            wind_direction_10m=120,
            surface_pressure=1008.0,
        ),
        hourly=HourlyWeatherBlock(
            time=["2026-12-01T12:00", "2026-12-01T13:00"],
            temperature_2m=[max_temp - 2, max_temp],
            relative_humidity_2m=[68, 65],
            apparent_temperature=[max_temp - 1, max_temp],
            precipitation_probability=[70 if rain_mm >= 20 else 10, 75 if rain_mm >= 20 else 15],
            precipitation=[rain_mm / 4, rain_mm / 4],
            weather_code=[code, code],
            wind_speed_10m=[wind_kmh / 2, wind_kmh],
            visibility=[10000, 10000],
        ),
        daily=DailyWeatherBlock(
            time=["2026-12-01", "2026-12-02"],
            temperature_2m_max=[max_temp, max_temp - 1],
            temperature_2m_min=[20.0, 19.5],
            precipitation_probability_max=[80 if rain_mm >= 20 else 10, 40],
            precipitation_sum=[rain_mm, 2.0],
            weather_code=[code, 1],
            uv_index_max=[8.5, 6.0],
            sunrise=["2026-12-01T06:45", "2026-12-02T06:46"],
            sunset=["2026-12-01T17:58", "2026-12-02T17:58"],
            wind_speed_10m_max=[wind_kmh, 15.0],
        ),
        fetched_at=datetime.now(timezone.utc),
    )


def test_risk_thresholds_and_agriculture() -> None:
    low = evaluate_weather_risks(_sample_weather(29.0, 5.0, 20.0))
    assert low[0].level == "Low"
    assert low[1].level == "Low"
    assert low[2].level == "Low"
    assert all(r.source_type == "internal_estimate" for r in low)

    high = evaluate_weather_risks(_sample_weather(41.2, 55.0, 62.0, code=95))
    assert high[0].level == "High"
    assert high[1].level == "High"
    assert high[2].level == "High"
    assert high[3].level == "High"

    ag = build_agriculture_advisories(_sample_weather(38.0, 32.0, 30.0))
    topics = {a.topic for a in ag}
    assert "Irrigation scheduling" in topics
    assert "Crop heat & evapotranspiration" in topics
    assert "Foliar spraying window" in topics
