import { render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { describe, expect, it } from "vitest";

import { WeatherProvider, displayTemp, useWeatherContext } from "@/features/weather/context";
import { condition, pageHead, weatherSchema } from "@/features/weather/data";
import { RiskSummary, WeatherIcon } from "@/features/weather/dashboard";

function ContextProbe(): ReactElement {
  const { place, fahrenheit, theme, language } = useWeatherContext();
  return (
    <div>
      <span>{place.name}</span>
      <span>{fahrenheit ? "F" : "C"}</span>
      <span>{theme}</span>
      <span>{language}</span>
    </div>
  );
}

describe("ClimateIQ UI helpers and components", () => {
  it("formats temperatures and weather conditions accurately", () => {
    expect(displayTemp(25, false)).toBe("25°");
    expect(displayTemp(25, true)).toBe("77°");
    expect(condition(0)).toBe("Clear skies");
    expect(condition(2)).toBe("Partly cloudy");
    expect(condition(63)).toBe("Rain showers");
    expect(condition(95)).toBe("Thunderstorms");
    const head = pageHead("Overview", "Test description");
    expect(head.meta[0]).toEqual({ title: "Overview · ClimateIQ" });
  });

  it("renders WeatherProvider defaults and RiskSummary badges cleanly", () => {
    const sample = weatherSchema.parse({
      latitude: 18.52,
      longitude: 73.85,
      timezone: "Asia/Kolkata",
      utc_offset_seconds: 19_800,
      current: {
        time: "2026-12-01T12:00",
        temperature_2m: 33,
        relative_humidity_2m: 55,
        apparent_temperature: 34,
        is_day: 1,
        precipitation: 0,
        weather_code: 0,
        wind_speed_10m: 12,
        wind_direction_10m: 90,
        surface_pressure: 1012,
      },
      hourly: {
        time: ["2026-12-01T12:00"],
        temperature_2m: [33],
        relative_humidity_2m: [55],
        apparent_temperature: [34],
        precipitation_probability: [10],
        precipitation: [0],
        weather_code: [0],
        wind_speed_10m: [12],
        visibility: [10_000],
      },
      daily: {
        time: ["2026-12-01", "2026-12-02"],
        temperature_2m_max: [35, 34],
        temperature_2m_min: [21, 20],
        precipitation_probability_max: [20, 15],
        precipitation_sum: [0, 25],
        weather_code: [0, 61],
        uv_index_max: [7, 6],
        sunrise: ["2026-12-01T06:45", "2026-12-02T06:46"],
        sunset: ["2026-12-01T17:58", "2026-12-02T17:58"],
        wind_speed_10m_max: [14, 40],
      },
    });

    render(
      <WeatherProvider>
        <ContextProbe />
        <WeatherIcon code={0} size={20} />
        <RiskSummary weather={sample} detailed />
      </WeatherProvider>,
    );

    expect(screen.getByText("Pune")).toBeInTheDocument();
    expect(screen.getByText("Heat stress")).toBeInTheDocument();
    expect(screen.getByText("Heavy rainfall")).toBeInTheDocument();
    expect(screen.getByText("Strong winds")).toBeInTheDocument();
    expect(screen.getAllByText("Moderate").length).toBe(3);
  });
});
