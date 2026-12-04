from __future__ import annotations

import time
from typing import Any, Callable, Coroutine, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.prediction_service import run_prediction_lab
from app.providers.imd import IMDProvider
from app.services.climate_service import (
    calculate_climate_anomalies,
    get_climate_projections,
    get_monthly_history,
)
from app.services.location_service import resolve_location
from app.services.risk_service import build_agriculture_advisories, evaluate_weather_risks
from app.services.weather_service import compare_locations_weather, get_weather_for_location

TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "get_current_weather",
        "description": "Retrieve live current weather conditions (temperature, humidity, wind, pressure, rain) for a city.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string", "description": "City name, e.g. Pune"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_weather_forecast",
        "description": "Retrieve hourly and 7-day forecast for a city.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "days": {"type": "integer", "default": 7},
            },
            "required": ["location"],
        },
    },
    {
        "name": "compare_locations",
        "description": "Compare current conditions and today's rain probability across two or more cities.",
        "parameters": {
            "type": "object",
            "properties": {
                "locations": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["locations"],
        },
    },
    {
        "name": "get_historical_climate",
        "description": "Retrieve monthly historical temperature and rainfall reanalysis for a city and year.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "year": {"type": "integer", "default": 2025},
            },
            "required": ["location"],
        },
    },
    {
        "name": "calculate_climate_anomaly",
        "description": "Compare a location's year temperature and rainfall against the 1991-2020 ERA5 baseline.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "year": {"type": "integer", "default": 2025},
            },
            "required": ["location"],
        },
    },
    {
        "name": "get_ml_prediction",
        "description": "Retrieve ML-corrected temperature forecast, 90% confidence interval, rain probability, and SHAP top drivers.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_prediction_accuracy",
        "description": "Retrieve held-out chronological evaluation metrics comparing Open-Meteo API vs ML models (MAE, RMSE, Precision/Recall).",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_weather_risk",
        "description": "Retrieve rule-based heat, heavy rainfall, wind, thunderstorm, and UV risk estimates for the next 48 hours.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_official_warnings",
        "description": "Check official IMD warning feed availability and active official alerts for a location.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_agriculture_advisory",
        "description": "Retrieve weather-grounded farming advisories (irrigation, heat stress, spraying window) for a location.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_climate_projections",
        "description": "Retrieve CMIP6 multi-model long-term climate projections (2025-2050) for a location.",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
    },
    {
        "name": "get_dashboard_context",
        "description": "Inspect the user's currently active ClimateIQ dashboard page, location, metric, and selected year.",
        "parameters": {"type": "object", "properties": {}},
    },
]


class ChatbotToolbox:
    """Validated tool executor bound to a DB session and page context."""

    def __init__(self, db: AsyncSession, page_context: Dict[str, Any]) -> None:
        self.db = db
        self.page_context = page_context

    async def execute(
        self, tool_name: str, arguments: Dict[str, Any]
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        started = time.perf_counter()
        status = "success"
        result: Dict[str, Any] = {}
        try:
            handler = self._get_handler(tool_name)
            result = await handler(arguments)
            summary = f"{tool_name} returned {len(str(result))} chars"
        except Exception as exc:
            status = "error"
            result = {"error": str(exc)}
            summary = f"{tool_name} failed: {exc}"
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        trace = {
            "tool_name": tool_name,
            "arguments": arguments,
            "status": status,
            "result_summary": summary,
            "duration_ms": duration_ms,
        }
        return result, trace

    def _get_handler(
        self, name: str
    ) -> Callable[[Dict[str, Any]], Coroutine[Any, Any, Dict[str, Any]]]:
        mapping: Dict[str, Callable[[Dict[str, Any]], Coroutine[Any, Any, Dict[str, Any]]]] = {
            "get_current_weather": self._tool_current_weather,
            "get_weather_forecast": self._tool_weather_forecast,
            "compare_locations": self._tool_compare_locations,
            "get_historical_climate": self._tool_historical_climate,
            "calculate_climate_anomaly": self._tool_climate_anomaly,
            "get_ml_prediction": self._tool_ml_prediction,
            "get_prediction_accuracy": self._tool_prediction_accuracy,
            "get_weather_risk": self._tool_weather_risk,
            "get_official_warnings": self._tool_official_warnings,
            "get_agriculture_advisory": self._tool_agriculture_advisory,
            "get_climate_projections": self._tool_climate_projections,
            "get_dashboard_context": self._tool_dashboard_context,
        }
        if name not in mapping:
            raise ValueError(f"Tool '{name}' is not in the approved ClimateIQ allowlist.")
        return mapping[name]

    async def _resolve_arg_loc(self, args: Dict[str, Any]):
        loc_name = str(args.get("location") or self.page_context.get("location_name") or "Pune")
        lat = self.page_context.get("latitude") if not args.get("location") else None
        lon = self.page_context.get("longitude") if not args.get("location") else None
        return await resolve_location(self.db, name=loc_name, latitude=lat, longitude=lon)

    async def _tool_current_weather(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, _ = await get_weather_for_location(self.db, loc)
        return {
            "location": loc.name,
            "country": loc.country,
            "temperature_c": w.current.temperature_2m,
            "feels_like_c": w.current.apparent_temperature,
            "humidity_percent": w.current.relative_humidity_2m,
            "wind_speed_kmh": w.current.wind_speed_10m,
            "precipitation_mm": w.current.precipitation,
            "pressure_hpa": w.current.surface_pressure,
            "rain_chance_today_pct": w.daily.precipitation_probability_max[0] if w.daily.precipitation_probability_max else 0,
            "timestamp": w.current.time,
            "timezone": w.timezone,
            "source": w.source,
            "is_stale": w.is_stale,
        }

    async def _tool_weather_forecast(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, _ = await get_weather_for_location(self.db, loc)
        days = max(1, min(int(args.get("days", 7)), len(w.daily.time)))
        daily_summary = [
            {
                "date": w.daily.time[i],
                "min_c": w.daily.temperature_2m_min[i],
                "max_c": w.daily.temperature_2m_max[i],
                "rain_prob_pct": w.daily.precipitation_probability_max[i],
                "rain_mm": w.daily.precipitation_sum[i],
                "max_wind_kmh": w.daily.wind_speed_10m_max[i],
            }
            for i in range(days)
        ]
        return {
            "location": loc.name,
            "timezone": w.timezone,
            "updated_at": w.current.time,
            "source": w.source,
            "daily": daily_summary,
        }

    async def _tool_compare_locations(self, args: Dict[str, Any]) -> Dict[str, Any]:
        locs = args.get("locations") or [self.page_context.get("location_name", "Pune"), "Mumbai"]
        comp = await compare_locations_weather(self.db, [str(x) for x in locs])
        return comp.model_dump(mode="json")

    async def _tool_historical_climate(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        yr = int(args.get("year") or self.page_context.get("year") or 2025)
        hist = await get_monthly_history(self.db, loc, yr)
        return hist.model_dump(mode="json")

    async def _tool_climate_anomaly(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        yr = int(args.get("year") or self.page_context.get("year") or 2025)
        anom = await calculate_climate_anomalies(self.db, loc, target_year=yr)
        return anom.model_dump(mode="json")

    async def _tool_ml_prediction(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, raw = await get_weather_for_location(self.db, loc)
        lab = await run_prediction_lab(self.db, loc, w, raw)
        return {
            "location": lab.location_name,
            "model_status": lab.model_status,
            "temp_model_version": lab.active_temp_model_version,
            "honest_assessment": lab.honest_assessment,
            "horizons": [h.model_dump(mode="json") for h in lab.horizon_predictions],
        }

    async def _tool_prediction_accuracy(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, raw = await get_weather_for_location(self.db, loc)
        lab = await run_prediction_lab(self.db, loc, w, raw)
        return {
            "location": lab.location_name,
            "test_period": lab.test_period,
            "honest_assessment": lab.honest_assessment,
            "evaluations": [e.model_dump(mode="json") for e in lab.evaluations[:6]],
        }

    async def _tool_weather_risk(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, _ = await get_weather_for_location(self.db, loc)
        risks = evaluate_weather_risks(w)
        return {
            "location": loc.name,
            "source_type": "internal_estimate",
            "note": "Rule-based ClimateIQ estimates, not official government warnings.",
            "timestamp": w.current.time,
            "risks": [r.model_dump(mode="json") for r in risks],
        }

    async def _tool_official_warnings(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        imd = IMDProvider()
        return await imd.fetch_district_warnings(loc.name)

    async def _tool_agriculture_advisory(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        w, _ = await get_weather_for_location(self.db, loc)
        return {
            "location": loc.name,
            "timestamp": w.current.time,
            "advisories": [a.model_dump(mode="json") for a in build_agriculture_advisories(w)],
        }

    async def _tool_climate_projections(self, args: Dict[str, Any]) -> Dict[str, Any]:
        loc = await self._resolve_arg_loc(args)
        proj = await get_climate_projections(self.db, loc, start_year=2025, end_year=2050)
        return {
            "location": proj.location_name,
            "models": proj.models,
            "limitations": proj.limitations,
            "sample_years": [
                p.model_dump(mode="json")
                for p in proj.temperature_series
                if p.year in (2025, 2030, 2040, 2050)
            ],
        }

    async def _tool_dashboard_context(self, _args: Dict[str, Any]) -> Dict[str, Any]:
        return dict(self.page_context)
