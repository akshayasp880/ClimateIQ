from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.database import AsyncSessionLocal
from app.ml.features import FEATURE_COLUMNS, build_feature_row
from app.ml.prediction_service import run_prediction_lab
from app.schemas.weather import (
    CurrentWeatherBlock,
    DailyWeatherBlock,
    HourlyWeatherBlock,
    NormalizedWeatherResponse,
)
from app.services.location_service import resolve_location


def test_feature_builder_no_nans() -> None:
    row = build_feature_row(
        timestamp_iso="2026-12-01T14:00:00",
        api_temp=29.5,
        api_humidity=55.0,
        api_pressure=1012.0,
        api_cloud_cover=25.0,
        api_wind_speed=12.0,
        api_precip=0.0,
        horizon_hours=24,
        latitude=18.52,
        longitude=73.85,
        rolling_24h_mean_temp=26.0,
    )
    assert set(row.keys()) == set(FEATURE_COLUMNS)


@pytest.mark.asyncio
async def test_prediction_lab_inference() -> None:
    times = [f"2026-12-0{(i // 24) + 1}T{i % 24:02d}:00" for i in range(96)]
    weather = NormalizedWeatherResponse(
        location_id="loc-pune",
        location_name="Pune",
        country="India",
        latitude=18.52,
        longitude=73.85,
        timezone="Asia/Kolkata",
        utc_offset_seconds=19800,
        current=CurrentWeatherBlock(
            time="2026-12-01T12:00",
            temperature_2m=29.0,
            relative_humidity_2m=50.0,
            apparent_temperature=29.5,
            is_day=1,
            precipitation=0.0,
            weather_code=0,
            wind_speed_10m=10.0,
            wind_direction_10m=90.0,
            surface_pressure=1010.0,
        ),
        hourly=HourlyWeatherBlock(
            time=times,
            temperature_2m=[25.0 + (i % 12) * 0.5 for i in range(96)],
            relative_humidity_2m=[60.0 for _ in range(96)],
            apparent_temperature=[26.0 for _ in range(96)],
            precipitation_probability=[10.0 for _ in range(96)],
            precipitation=[0.0 for _ in range(96)],
            weather_code=[0 for _ in range(96)],
            wind_speed_10m=[10.0 for _ in range(96)],
            visibility=[10000.0 for _ in range(96)],
        ),
        daily=DailyWeatherBlock(
            time=["2026-12-01", "2026-12-02", "2026-12-03"],
            temperature_2m_max=[31.0, 31.5, 30.8],
            temperature_2m_min=[19.0, 19.2, 18.8],
            precipitation_probability_max=[10.0, 20.0, 15.0],
            precipitation_sum=[0.0, 0.2, 0.0],
            weather_code=[0, 1, 0],
            uv_index_max=[7.0, 7.2, 6.8],
            sunrise=["2026-12-01T06:45", "2026-12-02T06:46", "2026-12-03T06:47"],
            sunset=["2026-12-01T17:58", "2026-12-02T17:58", "2026-12-03T17:58"],
            wind_speed_10m_max=[15.0, 16.0, 14.0],
        ),
        fetched_at=datetime.now(timezone.utc),
    )
    async with AsyncSessionLocal() as db:
        loc = await resolve_location(db, name="Pune")
        res = await run_prediction_lab(db, loc, weather)
        assert res.model_status == "ready"
        assert len(res.horizon_predictions) == 3
        for hp in res.horizon_predictions:
            assert hp.lower_bound_90_c < hp.ml_corrected_temperature_c < hp.upper_bound_90_c
            assert len(hp.shap_top_features) > 0
