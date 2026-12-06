from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.ml.prediction_service import run_prediction_lab
from app.providers import open_meteo as om_mod
from app.providers.met_no import MetNoClient, normalize_met_no_to_open_meteo
from app.services.location_service import find_or_create_location
from app.services.weather_service import get_weather_for_location


def _sample_met_no_payload() -> dict:
    base = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)
    timeseries = []
    for h in range(48):
        t = base + timedelta(hours=h)
        timeseries.append(
            {
                "time": t.isoformat().replace("+00:00", "Z"),
                "data": {
                    "instant": {
                        "details": {
                            "air_pressure_at_sea_level": 1014.0,
                            "air_temperature": 24.0 + (h % 12) * 0.5,
                            "cloud_area_fraction": 30.0,
                            "relative_humidity": 52.0,
                            "wind_from_direction": 120.0,
                            "wind_speed": 3.5,
                        }
                    },
                    "next_1_hours": {
                        "summary": {"symbol_code": "partlycloudy_day"},
                        "details": {"precipitation_amount": 0.2 if h % 10 == 0 else 0.0},
                    },
                },
            }
        )
    for h in range(48, 192, 6):
        t = base + timedelta(hours=h)
        timeseries.append(
            {
                "time": t.isoformat().replace("+00:00", "Z"),
                "data": {
                    "instant": {
                        "details": {
                            "air_pressure_at_sea_level": 1013.0,
                            "air_temperature": 25.0,
                            "cloud_area_fraction": 40.0,
                            "relative_humidity": 55.0,
                            "wind_from_direction": 140.0,
                            "wind_speed": 4.0,
                        }
                    },
                    "next_6_hours": {
                        "summary": {"symbol_code": "lightrain"},
                        "details": {"precipitation_amount": 1.2},
                    },
                },
            }
        )
    return {"properties": {"timeseries": timeseries}}


def test_normalize_met_no_to_open_meteo_structure() -> None:
    normalized = normalize_met_no_to_open_meteo(_sample_met_no_payload(), 18.5204, 73.8567)
    assert len(normalized["hourly"]["time"]) == 168
    assert len(normalized["daily"]["time"]) == 7
    assert normalized["_provider_name"] == "MET Norway"
    assert normalized["current"]["wind_speed_10m"] == pytest.approx(12.6, rel=0.05)


@pytest.mark.asyncio
async def test_open_meteo_429_falls_back_to_met_no(monkeypatch: pytest.MonkeyPatch) -> None:
    om_mod._open_meteo_cooldown_until = 0.0

    async def _fake_get_json(self, url, params, category, timeout=15.0, db=None):
        req = httpx.Request("GET", url)
        resp = httpx.Response(429, request=req, text="Too Many Requests")
        raise httpx.HTTPStatusError("429 Too Many Requests", request=req, response=resp)

    async def _fake_met_fetch(self, latitude, longitude, db=None):
        return normalize_met_no_to_open_meteo(_sample_met_no_payload(), latitude, longitude)

    monkeypatch.setattr(om_mod.OpenMeteoClient, "_get_json", _fake_get_json)
    monkeypatch.setattr(MetNoClient, "fetch_forecast", _fake_met_fetch)

    async with AsyncSessionLocal() as db:
        assert isinstance(db, AsyncSession)
        loc = await find_or_create_location(
            db,
            name="FallbackTestCity",
            country="India",
            latitude=19.1111,
            longitude=72.9999,
        )
        weather, raw = await get_weather_for_location(db, loc, force_refresh=True)
        assert "MET Norway" in weather.source
        assert len(weather.daily.time) == 7
        lab = await run_prediction_lab(db, loc, weather, raw)
        assert len(lab.horizon_predictions) == 3

    om_mod._open_meteo_cooldown_until = 0.0
