import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";

import { apiRequest } from "@/lib/api-client";

import {
  alertSubscriptionSchema,
  alertsResponseSchema,
  authSessionSchema,
  climateAnomalySchema,
  climateHistorySchema,
  climateProjectionSchema,
  climateTrendsSchema,
  compareResponseSchema,
  locationSchema,
  mapSnapshotSchema,
  predictionLabSchema,
  reportSchema,
  riskMonitorSchema,
  systemStatusSchema,
  userOutSchema,
  userPreferenceSchema,
  weatherSchema,
} from "./data";
import type {
  AlertsBundle,
  CitySnapshot,
  ClimateAnomalies,
  ClimateHistory,
  ClimateProjections,
  ClimateTrends,
  GeneratedReportItem,
  Place,
  PredictionLab,
  RiskMonitor,
  SubscriptionItem,
  SystemHealth,
  UserProfile,
  Weather,
  WeatherComparison,
} from "./data";

function locationParams(place: Place): string {
  const qs = new URLSearchParams({
    name: place.name,
    latitude: String(place.latitude),
    longitude: String(place.longitude),
    country: place.country,
  });
  if (place.id !== undefined && place.id.length > 0) {
    qs.set("location_id", place.id);
  }
  return qs.toString();
}

export const getWeather = createServerFn({ method: "GET" })
  .validator(locationSchema)
  .handler(async ({ data }): Promise<Weather> => {
    try {
      return await apiRequest(`/weather/current?${locationParams(data)}`, weatherSchema);
    } catch {
      const params = new URLSearchParams({
        latitude: String(data.latitude),
        longitude: String(data.longitude),
        timezone: "auto",
        forecast_days: "7",
        current:
          "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m,wind_direction_10m,surface_pressure",
        hourly:
          "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_speed_10m,visibility",
        daily:
          "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,weather_code,uv_index_max,sunrise,sunset,wind_speed_10m_max",
      });
      const response = await fetch(`https://api.open-meteo.com/v1/forecast?${params}`, {
        signal: AbortSignal.timeout(15_000),
      });
      if (!response.ok) {
        throw new Error("Weather data is temporarily unavailable. Please try again.");
      }
      return weatherSchema.parse(await response.json());
    }
  });

export const searchPlaces = createServerFn({ method: "GET" })
  .validator(z.object({ query: z.string().min(2).max(100) }))
  .handler(async ({ data }): Promise<Array<Place>> => {
    try {
      return await apiRequest(
        `/locations/search?q=${encodeURIComponent(data.query)}`,
        z.array(locationSchema),
      );
    } catch {
      const response = await fetch(
        `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(data.query)}&count=6&language=en&format=json`,
        { signal: AbortSignal.timeout(10_000) },
      );
      if (!response.ok) {
        throw new Error("Location search is unavailable.");
      }
      const result = z
        .object({
          results: z
            .array(
              z.object({
                name: z.string(),
                country: z.string().default(""),
                latitude: z.number(),
                longitude: z.number(),
              }),
            )
            .optional(),
        })
        .parse(await response.json());
      return result.results ?? [];
    }
  });

export function fetchSavedLocations(): Promise<Array<Place>> {
  return apiRequest("/locations/saved", z.array(locationSchema));
}

export function saveLocation(place: Place): Promise<Place> {
  return apiRequest("/locations", locationSchema, {
    method: "POST",
    body: JSON.stringify({
      name: place.name,
      state: place.state ?? "",
      country: place.country,
      latitude: place.latitude,
      longitude: place.longitude,
      timezone: place.timezone ?? "auto",
      is_default: place.is_default ?? false,
    }),
  });
}

export async function removeSavedLocation(locationId: string): Promise<void> {
  await apiRequest(
    `/locations/${encodeURIComponent(locationId)}`,
    z.object({ deleted: z.boolean() }),
    { method: "DELETE" },
  );
}

export function fetchWeatherComparison(cities: ReadonlyArray<string>): Promise<WeatherComparison> {
  const joined = encodeURIComponent(cities.join(","));
  return apiRequest(`/weather/compare?cities=${joined}`, compareResponseSchema);
}

export function fetchMapSnapshots(): Promise<Array<CitySnapshot>> {
  return apiRequest("/weather/map", mapSnapshotSchema);
}

export function fetchHistory(place: Place, year: number): Promise<ClimateHistory> {
  return apiRequest(
    `/climate/history?${locationParams(place)}&year=${String(year)}`,
    climateHistorySchema,
  );
}

export function fetchClimateTrends(
  place: Place,
  startA: number,
  endA: number,
  startB: number,
  endB: number,
): Promise<ClimateTrends> {
  return apiRequest(
    `/climate/trends?${locationParams(place)}&start_a=${String(startA)}&end_a=${String(endA)}&start_b=${String(startB)}&end_b=${String(endB)}`,
    climateTrendsSchema,
    { timeoutMs: 45_000 },
  );
}

export function fetchClimateAnomalies(place: Place, year: number): Promise<ClimateAnomalies> {
  return apiRequest(
    `/climate/anomalies?${locationParams(place)}&year=${String(year)}`,
    climateAnomalySchema,
    { timeoutMs: 45_000 },
  );
}

export function fetchClimateProjections(place: Place): Promise<ClimateProjections> {
  return apiRequest(
    `/climate/projections?${locationParams(place)}&start_year=2025&end_year=2050`,
    climateProjectionSchema,
    { timeoutMs: 45_000 },
  );
}

export function fetchPredictionLab(place: Place): Promise<PredictionLab> {
  return apiRequest(`/predictions/latest?${locationParams(place)}`, predictionLabSchema);
}

export function fetchRiskMonitor(place: Place): Promise<RiskMonitor> {
  return apiRequest(`/risks/current?${locationParams(place)}`, riskMonitorSchema);
}

export function fetchAlerts(place: Place): Promise<AlertsBundle> {
  return apiRequest(`/alerts?${locationParams(place)}`, alertsResponseSchema);
}

export function fetchAlertSubscriptions(): Promise<Array<SubscriptionItem>> {
  return apiRequest("/alerts/subscriptions", z.array(alertSubscriptionSchema));
}

export function createAlertSubscription(
  input: Readonly<{
    locationId: string;
    category: string;
    minSeverity: string;
    channel: string;
  }>,
): Promise<SubscriptionItem> {
  return apiRequest("/alerts/subscriptions", alertSubscriptionSchema, {
    method: "POST",
    body: JSON.stringify({
      location_id: input.locationId,
      category: input.category,
      min_severity: input.minSeverity,
      channel: input.channel,
    }),
  });
}

export async function deleteAlertSubscription(subId: string): Promise<void> {
  await apiRequest(
    `/alerts/subscriptions/${encodeURIComponent(subId)}`,
    z.object({ deleted: z.boolean() }),
    { method: "DELETE" },
  );
}

export function createBackendReport(
  input: Readonly<{
    place: Place;
    reportType: "pdf" | "csv";
    includeHistory: boolean;
    includeMl: boolean;
  }>,
): Promise<GeneratedReportItem> {
  return apiRequest("/reports", reportSchema, {
    method: "POST",
    body: JSON.stringify({
      location_id: input.place.id ?? null,
      location_name: input.place.name,
      latitude: input.place.latitude,
      longitude: input.place.longitude,
      report_type: input.reportType,
      include_history: input.includeHistory,
      include_ml: input.includeMl,
    }),
    timeoutMs: 45_000,
  });
}

export function fetchBackendReports(): Promise<Array<GeneratedReportItem>> {
  return apiRequest("/reports", z.array(reportSchema));
}

export function fetchSystemStatus(): Promise<SystemHealth> {
  return apiRequest("/system/status", systemStatusSchema);
}

export function loginAccount(
  email: string,
  password: string,
): Promise<z.infer<typeof authSessionSchema>> {
  return apiRequest("/auth/login", authSessionSchema, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function registerAccount(
  name: string,
  email: string,
  password: string,
): Promise<z.infer<typeof authSessionSchema>> {
  return apiRequest("/auth/register", authSessionSchema, {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
}

export function fetchCurrentUser(token: string): Promise<UserProfile> {
  return apiRequest("/users/me", userOutSchema, { token });
}

export function patchUserPreferences(
  prefs: Partial<z.infer<typeof userPreferenceSchema>>,
): Promise<z.infer<typeof userPreferenceSchema>> {
  return apiRequest("/users/me/preferences", userPreferenceSchema, {
    method: "PATCH",
    body: JSON.stringify(prefs),
  });
}
