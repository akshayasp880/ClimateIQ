import { describe, expect, it } from "vitest";
import { risks, hours, weatherSchema } from "@/features/weather/data";
function forecast(
  temperature: number,
  rain: number,
  wind: number,
): ReturnType<typeof weatherSchema.parse> {
  return weatherSchema.parse({
    latitude: 18.52,
    longitude: 73.85,
    timezone: "Asia/Kolkata",
    utc_offset_seconds: 19_800,
    current: {
      time: "2026-12-01T12:15",
      temperature_2m: temperature,
      relative_humidity_2m: 50,
      apparent_temperature: temperature,
      is_day: 1,
      precipitation: 0,
      weather_code: 0,
      wind_speed_10m: wind,
      wind_direction_10m: 90,
      surface_pressure: 1000,
    },
    hourly: {
      time: ["2026-12-01T11:00", "2026-12-01T12:00", "2026-12-01T13:00"],
      temperature_2m: [22, 24, 26],
      relative_humidity_2m: [50, 50, 50],
      apparent_temperature: [22, 24, 26],
      precipitation_probability: [0, 10, 20],
      precipitation: [0, 0, 1],
      weather_code: [0, 0, 3],
      wind_speed_10m: [10, 10, 10],
      visibility: [10_000, 10_000, 10_000],
    },
    daily: {
      time: ["2026-12-01"],
      temperature_2m_max: [temperature],
      temperature_2m_min: [20],
      precipitation_probability_max: [30],
      precipitation_sum: [rain],
      weather_code: [0],
      uv_index_max: [4],
      sunrise: ["2026-12-01T06:00"],
      sunset: ["2026-12-01T18:00"],
      wind_speed_10m_max: [wind],
    },
  });
}
describe("ClimateIQ forecast intelligence", () => {
  it("uses forecast hours from the current local hour onward", () => {
    expect(hours(forecast(30, 0, 10)).map((hour) => hour.label)).toEqual(["12:00", "13:00"]);
  });
  it("classifies heat risk at 32 and 40 Celsius", () => {
    expect(risks(forecast(31.9, 0, 10))[0]?.level).toBe("Low");
    expect(risks(forecast(32, 0, 10))[0]?.level).toBe("Moderate");
    expect(risks(forecast(40, 0, 10))[0]?.level).toBe("High");
  });
  it("classifies rainfall risk at 20 and 50 millimeters per day", () => {
    expect(risks(forecast(25, 19.9, 10))[1]?.level).toBe("Low");
    expect(risks(forecast(25, 20, 10))[1]?.level).toBe("Moderate");
    expect(risks(forecast(25, 50, 10))[1]?.level).toBe("High");
  });
  it("classifies wind risk at 35 and 60 kilometers per hour", () => {
    expect(risks(forecast(25, 0, 34.9))[2]?.level).toBe("Low");
    expect(risks(forecast(25, 0, 35))[2]?.level).toBe("Moderate");
    expect(risks(forecast(25, 0, 60))[2]?.level).toBe("High");
  });
});
