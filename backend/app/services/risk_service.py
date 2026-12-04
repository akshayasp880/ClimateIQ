from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location
from app.models.risk import RiskAssessment
from app.providers.imd import IMDProvider
from app.schemas.risk import (
    AgricultureAdvisoryItem,
    OfficialWarningFeedStatus,
    RiskItem,
    RiskMonitorResponse,
)
from app.schemas.weather import NormalizedWeatherResponse


def evaluate_weather_risks(weather: NormalizedWeatherResponse) -> List[RiskItem]:
    high_temp = max(weather.daily.temperature_2m_max[:2] or [weather.current.temperature_2m])
    max_rain = max(weather.daily.precipitation_sum[:2] or [weather.current.precipitation])
    max_wind = max(weather.daily.wind_speed_10m_max[:2] or [weather.current.wind_speed_10m])
    max_uv = max(weather.daily.uv_index_max[:2] or [0.0])
    codes = weather.daily.weather_code[:2] or [weather.current.weather_code]

    now = datetime.now(timezone.utc)
    valid_start = weather.daily.time[0] if weather.daily.time else now.date().isoformat()
    valid_end = (
        weather.daily.time[min(1, len(weather.daily.time) - 1)]
        if weather.daily.time
        else (now + timedelta(days=2)).date().isoformat()
    )

    heat_level = "High" if high_temp >= 40.0 else ("Moderate" if high_temp >= 32.0 else "Low")
    rain_level = "High" if max_rain >= 50.0 else ("Moderate" if max_rain >= 20.0 else "Low")
    wind_level = "High" if max_wind >= 60.0 else ("Moderate" if max_wind >= 35.0 else "Low")

    has_storm = any(c >= 95 for c in codes) or weather.current.weather_code >= 95
    storm_level = "High" if has_storm and max_wind >= 45 else ("Moderate" if has_storm else "Low")
    uv_level = "High" if max_uv >= 8.0 else ("Moderate" if max_uv >= 5.0 else "Low")

    return [
        RiskItem(
            category="Heat stress",
            level=heat_level,
            value=f"{round(high_temp)}°C",
            reason=f"Forecast maximum temperature reaches {high_temp:.1f}°C over the next 48 hours.",
            recommended_action=(
                "Stay hydrated, reschedule strenuous midday work, and check vulnerable individuals."
                if heat_level != "Low"
                else "Normal outdoor heat precautions are appropriate."
            ),
            valid_start=valid_start,
            valid_end=valid_end,
            source_type="internal_estimate",
        ),
        RiskItem(
            category="Heavy rainfall",
            level=rain_level,
            value=f"{max_rain:.1f} mm",
            reason=f"Daily rainfall forecast peaks at {max_rain:.1f} mm within the next 48 hours.",
            recommended_action=(
                "Avoid waterlogged roads, clear storm drains, and plan flexible travel."
                if rain_level != "Low"
                else "No heavy rainfall hazard threshold exceeded."
            ),
            valid_start=valid_start,
            valid_end=valid_end,
            source_type="internal_estimate",
        ),
        RiskItem(
            category="Strong winds",
            level=wind_level,
            value=f"{round(max_wind)} km/h",
            reason=f"Maximum forecast wind speed of {max_wind:.1f} km/h over 48 hours.",
            recommended_action=(
                "Secure loose outdoor equipment and exercise caution for two-wheelers/tall vehicles."
                if wind_level != "Low"
                else "Wind speeds remain favorable for routine outdoor activities."
            ),
            valid_start=valid_start,
            valid_end=valid_end,
            source_type="internal_estimate",
        ),
        RiskItem(
            category="Thunderstorm signal",
            level=storm_level,
            value="Active convective code" if has_storm else "No storm code",
            reason=(
                "Open-Meteo weather code indicates convective thunderstorm activity."
                if has_storm
                else "No thunderstorm weather codes detected in the 48-hour forecast."
            ),
            recommended_action=(
                "Monitor official IMD/local lightning bulletins and seek shelter if thunder is heard."
                if has_storm
                else "No thunderstorm signal currently present in forecast."
            ),
            valid_start=valid_start,
            valid_end=valid_end,
            source_type="internal_estimate",
        ),
        RiskItem(
            category="UV solar exposure",
            level=uv_level,
            value=f"UV {max_uv:.1f}",
            reason=f"Peak forecast UV index is {max_uv:.1f} during solar noon hours.",
            recommended_action=(
                "Use SPF 30+ sunscreen, UV sunglasses, and shade between 11:00 and 15:00."
                if uv_level != "Low"
                else "Standard sun protection is sufficient."
            ),
            valid_start=valid_start,
            valid_end=valid_end,
            source_type="internal_estimate",
        ),
    ]


def build_agriculture_advisories(weather: NormalizedWeatherResponse) -> List[AgricultureAdvisoryItem]:
    next_2_rain = sum(weather.daily.precipitation_sum[:2] or [0.0])
    next_2_prob = max(weather.daily.precipitation_probability_max[:2] or [0.0])
    high_temp = max(weather.daily.temperature_2m_max[:2] or [weather.current.temperature_2m])
    max_wind = max(weather.daily.wind_speed_10m_max[:2] or [weather.current.wind_speed_10m])
    humidity = weather.current.relative_humidity_2m

    advisories: List[AgricultureAdvisoryItem] = []

    if next_2_rain >= 15.0 or next_2_prob >= 60.0:
        advisories.append(
            AgricultureAdvisoryItem(
                topic="Irrigation scheduling",
                priority="High" if next_2_rain >= 30.0 else "Moderate",
                advisory="Consider postponing scheduled irrigation and inspecting field drainage channels.",
                reason=(
                    f"Forecast indicates {next_2_rain:.1f} mm cumulative rain over 48 hours "
                    f"(peak probability {next_2_prob:.0f}%)."
                ),
                applicable_window="Next 48 hours",
            )
        )
    else:
        advisories.append(
            AgricultureAdvisoryItem(
                topic="Irrigation scheduling",
                priority="Low",
                advisory="Proceed with normal soil-moisture-guided irrigation; minimal rainfall expected.",
                reason=f"48-hour forecast precipitation is {next_2_rain:.1f} mm ({next_2_prob:.0f}% max chance).",
                applicable_window="Next 48 hours",
            )
        )

    if high_temp >= 36.0:
        advisories.append(
            AgricultureAdvisoryItem(
                topic="Crop heat & evapotranspiration",
                priority="High" if high_temp >= 40.0 else "Moderate",
                advisory="Irrigate during early morning or evening to minimize evaporation loss and monitor leaf wilting.",
                reason=f"Peak forecast temperature reaches {high_temp:.1f}°C.",
                applicable_window="Next 48 hours",
            )
        )

    if max_wind >= 25.0:
        advisories.append(
            AgricultureAdvisoryItem(
                topic="Foliar spraying window",
                priority="Moderate" if max_wind < 40.0 else "High",
                advisory="Avoid pesticide or foliar fertilizer spraying during windy midday gusts to prevent drift.",
                reason=f"Peak forecast wind reaches {max_wind:.1f} km/h.",
                applicable_window="Next 48 hours",
            )
        )
    else:
        advisories.append(
            AgricultureAdvisoryItem(
                topic="Foliar spraying window",
                priority="Low",
                advisory="Calm wind speeds favor early-morning application if rain probability remains low.",
                reason=f"Peak wind forecast is {max_wind:.1f} km/h (current humidity {humidity:.0f}%).",
                applicable_window="Next 48 hours",
            )
        )

    return advisories


async def assess_and_record_risks(
    db: AsyncSession, location: Location, weather: NormalizedWeatherResponse
) -> RiskMonitorResponse:
    items = evaluate_weather_risks(weather)
    advisories = build_agriculture_advisories(weather)
    imd = IMDProvider()
    official_raw = await imd.fetch_district_warnings(location.name)

    now = datetime.now(timezone.utc)
    for item in items[:3]:
        db.add(
            RiskAssessment(
                location_id=location.id,
                risk_category=item.category,
                risk_level=item.level,
                value_display=item.value,
                reasons_json=[item.reason],
                recommended_action=item.recommended_action,
                valid_start=now,
                valid_end=now + timedelta(hours=48),
                source_type="internal_estimate",
                ruleset_version="rules-v1.0",
            )
        )
    await db.commit()

    return RiskMonitorResponse(
        location_name=location.name,
        latitude=location.latitude,
        longitude=location.longitude,
        timezone=weather.timezone,
        forecast_updated_at=weather.current.time,
        risks=items,
        agriculture_advisories=advisories,
        official_feed=OfficialWarningFeedStatus(
            provider=str(official_raw["provider"]),
            status=str(official_raw["status"]),
            message=str(official_raw["message"]),
            warnings=list(official_raw["warnings"]),
        ),
        generated_at=now,
    )
