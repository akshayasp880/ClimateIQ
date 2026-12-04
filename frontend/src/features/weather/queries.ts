import {
  fetchAlertSubscriptions,
  fetchAlerts,
  fetchBackendReports,
  fetchClimateAnomalies,
  fetchClimateProjections,
  fetchClimateTrends,
  fetchHistory,
  fetchMapSnapshots,
  fetchPredictionLab,
  fetchRiskMonitor,
  fetchSavedLocations,
  fetchSystemStatus,
  fetchWeatherComparison,
  getWeather,
} from "./weather.functions";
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
  Weather,
  WeatherComparison,
} from "./data";

type QueryOptions<T> = Readonly<{
  queryKey: Array<string | number>;
  queryFn: () => Promise<T>;
  staleTime: number;
  refetchInterval?: number;
  retry?: boolean;
}>;

export function weatherQuery(place: Place): QueryOptions<Weather> {
  return {
    queryKey: ["weather", place.latitude, place.longitude],
    queryFn: () => getWeather({ data: place }),
    staleTime: 300_000,
    refetchInterval: 300_000,
    retry: false,
  };
}

export function historyQuery(place: Place, year: number): QueryOptions<ClimateHistory> {
  return {
    queryKey: ["history", place.latitude, place.longitude, year],
    queryFn: () => fetchHistory(place, year),
    staleTime: 3_600_000,
  };
}

export function trendsQuery(
  place: Place,
  startA: number,
  endA: number,
  startB: number,
  endB: number,
): QueryOptions<ClimateTrends> {
  return {
    queryKey: ["trends", place.latitude, place.longitude, startA, endA, startB, endB],
    queryFn: () => fetchClimateTrends(place, startA, endA, startB, endB),
    staleTime: 3_600_000,
  };
}

export function anomaliesQuery(place: Place, year: number): QueryOptions<ClimateAnomalies> {
  return {
    queryKey: ["anomalies", place.latitude, place.longitude, year],
    queryFn: () => fetchClimateAnomalies(place, year),
    staleTime: 3_600_000,
  };
}

export function projectionsQuery(place: Place): QueryOptions<ClimateProjections> {
  return {
    queryKey: ["projections", place.latitude, place.longitude],
    queryFn: () => fetchClimateProjections(place),
    staleTime: 3_600_000,
  };
}

export function predictionLabQuery(place: Place): QueryOptions<PredictionLab> {
  return {
    queryKey: ["prediction-lab", place.latitude, place.longitude],
    queryFn: () => fetchPredictionLab(place),
    staleTime: 300_000,
  };
}

export function riskMonitorQuery(place: Place): QueryOptions<RiskMonitor> {
  return {
    queryKey: ["risk-monitor", place.latitude, place.longitude],
    queryFn: () => fetchRiskMonitor(place),
    staleTime: 300_000,
  };
}

export function alertsQuery(place: Place): QueryOptions<AlertsBundle> {
  return {
    queryKey: ["alerts", place.latitude, place.longitude],
    queryFn: () => fetchAlerts(place),
    staleTime: 300_000,
  };
}

export function subscriptionsQuery(): QueryOptions<Array<SubscriptionItem>> {
  return {
    queryKey: ["alert-subscriptions"],
    queryFn: fetchAlertSubscriptions,
    staleTime: 60_000,
  };
}

export function reportsQuery(): QueryOptions<Array<GeneratedReportItem>> {
  return {
    queryKey: ["generated-reports"],
    queryFn: fetchBackendReports,
    staleTime: 60_000,
  };
}

export function compareQuery(cities: ReadonlyArray<string>): QueryOptions<WeatherComparison> {
  return {
    queryKey: ["compare", ...cities],
    queryFn: () => fetchWeatherComparison(cities),
    staleTime: 300_000,
  };
}

export function mapSnapshotsQuery(): QueryOptions<Array<CitySnapshot>> {
  return {
    queryKey: ["map-snapshots"],
    queryFn: fetchMapSnapshots,
    staleTime: 300_000,
  };
}

export function savedLocationsQuery(): QueryOptions<Array<Place>> {
  return {
    queryKey: ["saved-locations"],
    queryFn: fetchSavedLocations,
    staleTime: 300_000,
  };
}

export function systemStatusQuery(): QueryOptions<SystemHealth> {
  return {
    queryKey: ["system-status"],
    queryFn: fetchSystemStatus,
    staleTime: 60_000,
  };
}
