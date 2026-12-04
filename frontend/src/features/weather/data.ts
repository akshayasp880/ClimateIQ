import { z } from "zod";

export const locationSchema = z.object({
  id: z.string().optional(),
  name: z.string().min(1).max(100),
  state: z.string().max(120).optional(),
  country: z.string().max(100),
  latitude: z.number().min(-90).max(90),
  longitude: z.number().min(-180).max(180),
  timezone: z.string().max(64).optional(),
  is_default: z.boolean().optional(),
});
export type Place = Readonly<z.infer<typeof locationSchema>>;

export const initialPlace: Place = {
  name: "Pune",
  country: "India",
  latitude: 18.5204,
  longitude: 73.8567,
  timezone: "Asia/Kolkata",
};

export const places: ReadonlyArray<Place> = [
  initialPlace,
  { name: "Mumbai", country: "India", latitude: 19.076, longitude: 72.8777 },
  { name: "New Delhi", country: "India", latitude: 28.6139, longitude: 77.209 },
  { name: "Bengaluru", country: "India", latitude: 12.9716, longitude: 77.5946 },
  { name: "Chennai", country: "India", latitude: 13.0827, longitude: 80.2707 },
  { name: "London", country: "United Kingdom", latitude: 51.5074, longitude: -0.1278 },
];

export const weatherSchema = z.object({
  location_id: z.string().nullable().optional(),
  location_name: z.string().optional(),
  country: z.string().optional(),
  latitude: z.number(),
  longitude: z.number(),
  timezone: z.string(),
  utc_offset_seconds: z.number(),
  source: z.string().optional(),
  fetched_at: z.string().optional(),
  is_stale: z.boolean().optional(),
  stale_reason: z.string().nullable().optional(),
  current: z.object({
    time: z.string(),
    temperature_2m: z.number(),
    relative_humidity_2m: z.number(),
    apparent_temperature: z.number(),
    is_day: z.number(),
    precipitation: z.number(),
    weather_code: z.number(),
    wind_speed_10m: z.number(),
    wind_direction_10m: z.number(),
    surface_pressure: z.number(),
  }),
  hourly: z.object({
    time: z.array(z.string()),
    temperature_2m: z.array(z.number()),
    relative_humidity_2m: z.array(z.number()),
    apparent_temperature: z.array(z.number()),
    precipitation_probability: z.array(z.number()),
    precipitation: z.array(z.number()),
    weather_code: z.array(z.number()),
    wind_speed_10m: z.array(z.number()),
    visibility: z.array(z.number()),
  }),
  daily: z.object({
    time: z.array(z.string()),
    temperature_2m_max: z.array(z.number()),
    temperature_2m_min: z.array(z.number()),
    precipitation_probability_max: z.array(z.number()),
    precipitation_sum: z.array(z.number()),
    weather_code: z.array(z.number()),
    uv_index_max: z.array(z.number()),
    sunrise: z.array(z.string()),
    sunset: z.array(z.string()),
    wind_speed_10m_max: z.array(z.number()),
  }),
});
export type Weather = Readonly<z.infer<typeof weatherSchema>>;

export const compareResponseSchema = z.object({
  locations: z.array(
    z.object({
      location_name: z.string(),
      country: z.string(),
      latitude: z.number(),
      longitude: z.number(),
      timezone: z.string(),
      temperature_c: z.number(),
      feels_like_c: z.number(),
      humidity_percent: z.number(),
      rain_probability_today: z.number(),
      precipitation_today_mm: z.number(),
      wind_speed_kmh: z.number(),
      weather_code: z.number(),
      timestamp: z.string(),
      source: z.string(),
      is_stale: z.boolean(),
    }),
  ),
  compared_at: z.string(),
});
export type WeatherComparison = Readonly<z.infer<typeof compareResponseSchema>>;

export const mapSnapshotSchema = z.array(
  z.object({
    location_id: z.string(),
    name: z.string(),
    country: z.string(),
    latitude: z.number(),
    longitude: z.number(),
    temperature_c: z.number(),
    precipitation_mm: z.number(),
    rain_probability: z.number(),
    wind_speed_kmh: z.number(),
    humidity_percent: z.number(),
    weather_code: z.number(),
    highest_risk_level: z.string(),
    updated_at: z.string(),
  }),
);
export type CitySnapshot = Readonly<z.infer<typeof mapSnapshotSchema>[number]>;

export const climateHistorySchema = z.object({
  location_name: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  year: z.number(),
  aggregation: z.string(),
  source: z.string(),
  data_kind: z.string(),
  note: z.string(),
  series: z.array(
    z.object({
      month: z.string(),
      month_num: z.number(),
      temperature: z.number().nullable(),
      temp_max: z.number().nullable(),
      temp_min: z.number().nullable(),
      rainfall: z.number(),
    }),
  ),
});
export type ClimateHistory = Readonly<z.infer<typeof climateHistorySchema>>;

export const climateTrendsSchema = z.object({
  location_name: z.string(),
  period_a: z.string(),
  period_b: z.string(),
  period_a_mean_temp: z.number().nullable(),
  period_b_mean_temp: z.number().nullable(),
  temp_change_c: z.number().nullable(),
  period_a_annual_rain_mm: z.number(),
  period_b_annual_rain_mm: z.number(),
  rain_change_percent: z.number().nullable(),
  source: z.string(),
  monthly_comparison: z.array(
    z.object({
      month: z.string(),
      period_a_temp: z.number().nullable(),
      period_b_temp: z.number().nullable(),
      period_a_rain: z.number(),
      period_b_rain: z.number(),
      temp_delta: z.number().nullable(),
      rain_delta: z.number(),
    }),
  ),
});
export type ClimateTrends = Readonly<z.infer<typeof climateTrendsSchema>>;

export const climateAnomalySchema = z.object({
  location_name: z.string(),
  target_year: z.number(),
  baseline_period: z.string(),
  dataset_source: z.string(),
  annual_observed_mean_c: z.number().nullable(),
  annual_baseline_mean_c: z.number().nullable(),
  annual_temp_anomaly_c: z.number().nullable(),
  isolation_forest_flag: z.string(),
  summary: z.string(),
  monthly: z.array(
    z.object({
      month: z.string(),
      month_num: z.number(),
      observed_temp_c: z.number().nullable(),
      baseline_temp_c: z.number().nullable(),
      temp_anomaly_c: z.number().nullable(),
      observed_rain_mm: z.number(),
      baseline_rain_mm: z.number(),
      rain_departure_pct: z.number().nullable(),
      z_score: z.number().nullable(),
      is_unusual: z.boolean(),
    }),
  ),
});
export type ClimateAnomalies = Readonly<z.infer<typeof climateAnomalySchema>>;

export const climateProjectionSchema = z.object({
  location_name: z.string(),
  start_year: z.number(),
  end_year: z.number(),
  models: z.array(z.string()),
  source: z.string(),
  limitations: z.string(),
  temperature_series: z.array(
    z.object({
      year: z.number(),
      models: z.record(z.string(), z.number().nullable()),
      ensemble_mean: z.number().nullable(),
      ensemble_min: z.number().nullable(),
      ensemble_max: z.number().nullable(),
    }),
  ),
  precipitation_series: z.array(
    z.object({
      year: z.number(),
      models: z.record(z.string(), z.number().nullable()),
      ensemble_mean: z.number().nullable(),
      ensemble_min: z.number().nullable(),
      ensemble_max: z.number().nullable(),
    }),
  ),
});
export type ClimateProjections = Readonly<z.infer<typeof climateProjectionSchema>>;

export const predictionLabSchema = z.object({
  location_name: z.string(),
  model_status: z.string(),
  active_temp_model_version: z.string(),
  active_rain_model_version: z.string(),
  trained_at: z.string(),
  training_cities: z.array(z.string()),
  train_period: z.string(),
  validation_period: z.string(),
  test_period: z.string(),
  data_provenance: z.string(),
  horizon_predictions: z.array(
    z.object({
      horizon_hours: z.number(),
      valid_time: z.string(),
      api_temperature_c: z.number(),
      predicted_error_c: z.number(),
      ml_corrected_temperature_c: z.number(),
      lower_bound_90_c: z.number(),
      upper_bound_90_c: z.number(),
      api_rain_prob_pct: z.number(),
      ml_rain_probability_pct: z.number(),
      ml_expected_rain_mm: z.number(),
      shap_top_features: z.array(
        z.object({
          feature: z.string(),
          label: z.string(),
          value: z.number(),
          shap_value: z.number(),
          direction: z.string(),
        }),
      ),
    }),
  ),
  evaluations: z.array(
    z.object({
      model_name: z.string(),
      model_version: z.string(),
      algorithm: z.string(),
      target_variable: z.string(),
      test_period: z.string(),
      lead_time_hours: z.number(),
      baseline_mae: z.number().nullable(),
      model_mae: z.number().nullable(),
      mae_improvement_pct: z.number().nullable(),
      baseline_rmse: z.number().nullable(),
      model_rmse: z.number().nullable(),
      precision_score: z.number().nullable(),
      recall_score: z.number().nullable(),
      f1_score: z.number().nullable(),
      brier_score: z.number().nullable(),
      interval_coverage_90: z.number().nullable(),
      interval_mean_width_c: z.number().nullable(),
      sample_count: z.number(),
    }),
  ),
  held_out_series: z.array(
    z.object({
      timestamp: z.string(),
      city: z.string(),
      horizon_hours: z.number(),
      observed_temp_c: z.number(),
      api_forecast_c: z.number(),
      ml_corrected_c: z.number(),
      lower_bound_c: z.number(),
      upper_bound_c: z.number(),
    }),
  ),
  honest_assessment: z.string(),
  generated_at: z.string(),
});
export type PredictionLab = Readonly<z.infer<typeof predictionLabSchema>>;

export const riskMonitorSchema = z.object({
  location_name: z.string(),
  latitude: z.number(),
  longitude: z.number(),
  timezone: z.string(),
  forecast_updated_at: z.string(),
  risks: z.array(
    z.object({
      category: z.string(),
      level: z.string(),
      value: z.string(),
      reason: z.string(),
      recommended_action: z.string(),
      valid_start: z.string(),
      valid_end: z.string(),
      source_type: z.string(),
      ruleset_version: z.string(),
    }),
  ),
  agriculture_advisories: z.array(
    z.object({
      topic: z.string(),
      priority: z.string(),
      advisory: z.string(),
      reason: z.string(),
      applicable_window: z.string(),
    }),
  ),
  official_feed: z.object({
    provider: z.string(),
    status: z.string(),
    message: z.string(),
    warnings: z.array(z.record(z.string(), z.unknown())),
  }),
  generated_at: z.string(),
});
export type RiskMonitor = Readonly<z.infer<typeof riskMonitorSchema>>;

export const alertItemSchema = z.object({
  id: z.string(),
  location_id: z.string(),
  location_name: z.string(),
  provider: z.string(),
  official_alert_id: z.string().nullable(),
  source_type: z.string(),
  category: z.string(),
  severity: z.string(),
  title: z.string(),
  message: z.string(),
  issued_at: z.string(),
  expires_at: z.string(),
  is_active: z.boolean(),
});

export const alertsResponseSchema = z.object({
  location_name: z.string(),
  active_alerts: z.array(alertItemSchema),
  history: z.array(alertItemSchema),
  official_feed_status: z.string(),
  official_feed_note: z.string(),
});
export type AlertsBundle = Readonly<z.infer<typeof alertsResponseSchema>>;

export const alertSubscriptionSchema = z.object({
  id: z.string(),
  location_id: z.string(),
  location_name: z.string(),
  category: z.string(),
  min_severity: z.string(),
  channel: z.string(),
  is_active: z.boolean(),
  created_at: z.string(),
});
export type SubscriptionItem = Readonly<z.infer<typeof alertSubscriptionSchema>>;

export const reportSchema = z.object({
  id: z.string(),
  location_id: z.string(),
  location_name: z.string(),
  report_type: z.string(),
  title: z.string(),
  filename: z.string(),
  start_date: z.string(),
  end_date: z.string(),
  status: z.string(),
  download_url: z.string(),
  created_at: z.string(),
});
export type GeneratedReportItem = Readonly<z.infer<typeof reportSchema>>;

export const systemStatusSchema = z.object({
  status: z.string(),
  database: z.string(),
  ml_engine: z.object({
    status: z.string(),
    temp_model: z.string().nullable(),
    rain_model: z.string().nullable(),
  }),
  climatebot_mode: z.string(),
  imd_feed_status: z.string(),
  total_upstream_fetches: z.number(),
});
export type SystemHealth = Readonly<z.infer<typeof systemStatusSchema>>;

export const userPreferenceSchema = z.object({
  preferred_unit: z.enum(["celsius", "fahrenheit"]),
  preferred_language: z.enum(["en", "hi", "mr"]),
  theme: z.enum(["dark", "light"]),
  notification_enabled: z.boolean(),
});

export const userOutSchema = z.object({
  id: z.string(),
  name: z.string(),
  email: z.string(),
  is_active: z.boolean(),
  created_at: z.string(),
  preferences: userPreferenceSchema,
});
export type UserProfile = Readonly<z.infer<typeof userOutSchema>>;

export const authSessionSchema = z.object({
  user: userOutSchema,
  tokens: z.object({
    access_token: z.string(),
    refresh_token: z.string(),
    token_type: z.string(),
  }),
});

export type Hour = Readonly<{
  time: string;
  label: string;
  temperature: number;
  rain: number;
  precipitation: number;
  humidity: number;
  wind: number;
  code: number;
}>;

export function hours(weather: Weather): ReadonlyArray<Hour> {
  const start = weather.hourly.time.findIndex((time) => time >= weather.current.time.slice(0, 13));
  const offset = Math.max(0, start);
  return weather.hourly.time.slice(offset, offset + 24).map((time, index) => ({
    time,
    label: `${time.slice(11, 13)}:00`,
    temperature: weather.hourly.temperature_2m[offset + index] ?? 0,
    rain: weather.hourly.precipitation_probability[offset + index] ?? 0,
    precipitation: weather.hourly.precipitation[offset + index] ?? 0,
    humidity: weather.hourly.relative_humidity_2m[offset + index] ?? 0,
    wind: weather.hourly.wind_speed_10m[offset + index] ?? 0,
    code: weather.hourly.weather_code[offset + index] ?? 0,
  }));
}

export function condition(code: number): string {
  if (code === 0) {
    return "Clear skies";
  }
  if (code < 3) {
    return "Partly cloudy";
  }
  if (code === 3) {
    return "Overcast";
  }
  if (code < 50) {
    return "Foggy";
  }
  if (code < 70) {
    return "Rain showers";
  }
  if (code < 80) {
    return "Snow";
  }
  if (code < 95) {
    return "Rain showers";
  }
  return "Thunderstorms";
}

export type Risk = Readonly<{
  name: string;
  level: "Low" | "Moderate" | "High";
  value: string;
  reason: string;
  action: string;
}>;

export function risks(weather: Weather): ReadonlyArray<Risk> {
  const high = Math.max(...weather.daily.temperature_2m_max.slice(0, 2));
  const rain = Math.max(...weather.daily.precipitation_sum.slice(0, 2));
  const wind = Math.max(...weather.daily.wind_speed_10m_max.slice(0, 2));
  return [
    {
      name: "Heat stress",
      level: high >= 40 ? "High" : high >= 32 ? "Moderate" : "Low",
      value: `${Math.round(high)}°C`,
      reason: `Forecast maximum of ${high.toFixed(1)}°C over the next 48 hours.`,
      action:
        high >= 32
          ? "Stay hydrated and limit prolonged midday exposure."
          : "Normal outdoor precautions are appropriate.",
    },
    {
      name: "Heavy rainfall",
      level: rain >= 50 ? "High" : rain >= 20 ? "Moderate" : "Low",
      value: `${rain.toFixed(1)} mm`,
      reason: `Up to ${rain.toFixed(1)} mm of daily precipitation forecast.`,
      action:
        rain >= 20
          ? "Watch for local flooding and avoid waterlogged roads."
          : "No heavy rainfall signal in the forecast.",
    },
    {
      name: "Strong winds",
      level: wind >= 60 ? "High" : wind >= 35 ? "Moderate" : "Low",
      value: `${Math.round(wind)} km/h`,
      reason: `Maximum forecast wind speed of ${wind.toFixed(1)} km/h.`,
      action:
        wind >= 35
          ? "Secure loose outdoor items and use caution when travelling."
          : "Wind conditions are favorable for outdoor activities.",
    },
  ];
}

type PageMetadata = Readonly<{
  meta: Array<
    { title: string } | { name: string; content: string } | { property: string; content: string }
  >;
}>;

export function pageHead(title: string, description: string): PageMetadata {
  return {
    meta: [
      { title: `${title} · ClimateIQ` },
      { name: "description", content: description },
      { property: "og:title", content: `${title} · ClimateIQ` },
      { property: "og:description", content: description },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  };
}
