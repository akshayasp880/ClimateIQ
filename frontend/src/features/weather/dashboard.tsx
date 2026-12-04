import { useState } from "react";
import type { ReactElement } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  ArrowUpRight,
  CalendarDays,
  ChevronRight,
  Cloud,
  CloudLightning,
  CloudRain,
  CloudSun,
  Droplets,
  Eye,
  FlaskConical,
  Gauge,
  MapPin,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Sun,
  Sunrise,
  Sunset,
  Thermometer,
  Wind,
} from "lucide-react";

import { Button } from "@/components/ui/button";

import { ForecastChart } from "./charts";
import { displayTemp, useWeatherContext } from "./context";
import { condition, hours, risks } from "./data";
import type { Weather } from "./data";
import { WeatherMap } from "./map";
import {
  anomaliesQuery,
  mapSnapshotsQuery,
  predictionLabQuery,
  weatherQuery,
} from "./queries";

export function WeatherIcon({
  code,
  size = 24,
}: Readonly<{ code: number; size?: number }>): ReactElement {
  if (code === 0) {
    return <Sun size={size} className="weather-sun" />;
  }
  if (code < 3) {
    return <CloudSun size={size} className="weather-sun" />;
  }
  if (code < 50) {
    return <Cloud size={size} className="text-muted-foreground" />;
  }
  if (code < 70 || (code >= 80 && code < 95)) {
    return <CloudRain size={size} className="text-primary" />;
  }
  if (code < 80) {
    return <Snowflake size={size} className="text-primary" />;
  }
  return <CloudLightning size={size} className="weather-sun" />;
}

export function DailyForecast({ weather }: Readonly<{ weather: Weather }>): ReactElement {
  const { fahrenheit } = useWeatherContext();
  return (
    <div className="daily-panel panel">
      <div className="panel-heading">
        <div>
          <h2>7-day outlook</h2>
          <p>Your week, at a glance</p>
        </div>
        <CalendarDays size={18} className="text-muted-foreground" />
      </div>
      <div className="daily-list">
        {weather.daily.time.map((date, index) => (
          <div className="day-row" key={date}>
            <span className="day-label">
              {index === 0
                ? "Today"
                : new Date(`${date}T12:00:00`).toLocaleDateString("en", { weekday: "short" })}
            </span>
            <WeatherIcon code={weather.daily.weather_code[index] ?? 0} size={22} />
            <span className="day-rain">
              <Droplets size={12} />
              {weather.daily.precipitation_probability_max[index]}%
            </span>
            <span className="day-low">
              {displayTemp(weather.daily.temperature_2m_min[index] ?? 0, fahrenheit)}
            </span>
            <div className="temperature-track">
              <div className={`temperature-bar day-bar-${index}`} />
            </div>
            <span className="day-high">
              {displayTemp(weather.daily.temperature_2m_max[index] ?? 0, fahrenheit)}
            </span>
          </div>
        ))}
      </div>
      <Button variant="ghost" className="panel-footer-link" asChild>
        <Link to="/forecast">
          View detailed forecast
          <ChevronRight size={15} />
        </Link>
      </Button>
    </div>
  );
}

export function RiskSummary({
  weather,
  detailed = false,
}: Readonly<{ weather: Weather; detailed?: boolean }>): ReactElement {
  const assessments = risks(weather);
  const icons = [Thermometer, CloudRain, Wind];
  return (
    <div className={detailed ? "risk-detail-grid" : "risk-summary-grid"}>
      {assessments.map((risk, index) => {
        const Icon = icons[index] ?? ShieldCheck;
        return (
          <article key={risk.name} className={`risk-item ${risk.level.toLowerCase()}`}>
            <div className="risk-top">
              <Icon size={19} />
              <span className={`risk-badge ${risk.level.toLowerCase()}`}>{risk.level}</span>
            </div>
            <h3>{risk.name}</h3>
            <p>
              {detailed
                ? risk.reason
                : risk.level === "Low"
                  ? "No significant risk expected"
                  : "Stay aware of conditions"}
            </p>
            {detailed && (
              <>
                <strong className="risk-value">{risk.value}</strong>
                <p>{risk.action}</p>
                <small>Rule-based estimate · Next 48 hours · Open-Meteo</small>
              </>
            )}
          </article>
        );
      })}
    </div>
  );
}

export function Dashboard(): ReactElement {
  const { place, fahrenheit, selectPlace } = useWeatherContext();
  const {
    data: weather,
    isError: weatherError,
    isPending: weatherPending,
    refetch: refetchWeather,
  } = useQuery(weatherQuery(place));
  const { data: mlLab } = useQuery(predictionLabQuery(place));
  const { data: anomaly } = useQuery(anomaliesQuery(place, 2025));
  const { data: mapSnapshots } = useQuery(mapSnapshotsQuery());
  const [insightClosed, setInsightClosed] = useState(false);

  if (weather === undefined) {
    return (
      <section className="loading-panel panel" role={weatherError ? "alert" : undefined}>
        <CloudSun size={32} className={weatherPending ? "pulse" : undefined} />
        <h1>{weatherError ? "Live weather is unavailable" : "Your weather is on its way."}</h1>
        <p>
          {weatherError
            ? `We couldn't retrieve current conditions for ${place.name}. Please try again shortly.`
            : "Connecting to live forecasts…"}
        </p>
        {weatherError && (
          <Button variant="outline" onClick={() => void refetchWeather()}>
            Try again
          </Button>
        )}
      </section>
    );
  }

  const current = weather.current;
  const forecastHours = hours(weather);
  const rainHour = forecastHours.find((hour) => hour.rain >= 50);
  const firstRisk = risks(weather).find((risk) => risk.level !== "Low");

  const nextHorizon = mlLab?.horizon_predictions[0];

  const metrics = [
    {
      label: "Feels like",
      value: displayTemp(current.apparent_temperature, fahrenheit),
      unit: fahrenheit ? "F" : "C",
      detail: "Apparent temperature",
      icon: Thermometer,
      tone: "metric-cyan",
    },
    {
      label: "Humidity",
      value: String(Math.round(current.relative_humidity_2m)),
      unit: "%",
      detail: current.relative_humidity_2m > 70 ? "High humidity" : "Comfortable conditions",
      icon: Droplets,
      tone: "metric-blue",
    },
    {
      label: "Wind speed",
      value: current.wind_speed_10m.toFixed(1),
      unit: "km/h",
      detail: `${Math.round(current.wind_direction_10m)}° · ${current.wind_speed_10m < 20 ? "Light breeze" : "Breezy"}`,
      icon: Wind,
      tone: "metric-teal",
    },
    {
      label: "Precipitation",
      value: current.precipitation.toFixed(1),
      unit: "mm",
      detail: `${Math.round(weather.daily.precipitation_probability_max[0] ?? 0)}% chance today`,
      icon: CloudRain,
      tone: "metric-blue",
    },
  ];

  return (
    <>
      <div className="page-title-row">
        <div>
          <div className="eyebrow">YOUR CLIMATE, IN FOCUS</div>
          <h1>Weather overview</h1>
          <p>Real-time conditions, ML calibration, and risk intelligence.</p>
        </div>
        <span className="date-label">
          <CalendarDays size={15} />
          {new Date(`${current.time.slice(0, 10)}T12:00:00`).toLocaleDateString("en", {
            weekday: "short",
            month: "short",
            day: "numeric",
            year: "numeric",
          })}
        </span>
      </div>

      {weather.is_stale === true && (
        <div className="stale-banner" role="alert">
          <AlertTriangle size={18} />
          <span>
            {weather.stale_reason ?? "Showing cached weather snapshot due to upstream unavailability."}
          </span>
        </div>
      )}

      {!insightClosed && (
        <div className="insight-banner">
          <span className="insight-symbol">
            <Sparkles size={18} />
          </span>
          <div>
            <strong>Your daily weather intelligence briefing</strong>
            <span>
              {rainHour === undefined
                ? firstRisk === undefined
                  ? "A calm forecast ahead. A good day to make the most of the outdoors."
                  : firstRisk.action
                : `Rain is likely around ${rainHour.label}. Carry an umbrella if you're heading out.`}
            </span>
          </div>
          <Button variant="ghost" size="sm" asChild>
            <Link to="/climatebot">
              Ask ClimateBot
              <ArrowUpRight size={14} />
            </Link>
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Dismiss briefing"
            onClick={() => {
              setInsightClosed(true);
            }}
          >
            <span aria-hidden>×</span>
          </Button>
        </div>
      )}

      <div className="conditions-grid">
        <section className="current-weather panel">
          <div className="current-location">
            <div>
              <h2>
                <MapPin size={16} />
                {place.name}, {place.country}
              </h2>
              <span>Current conditions · {current.time.slice(11, 16)} local</span>
            </div>
            <span className="live-badge">
              <i />
              {weather.is_stale === true ? "CACHED" : "LIVE"}
            </span>
          </div>
          <div className="current-main">
            <div>
              <div className="main-temperature">
                {displayTemp(current.temperature_2m, fahrenheit)}
                <span>{fahrenheit ? "F" : "C"}</span>
              </div>
              <h3>{condition(current.weather_code)}</h3>
              <p>
                H: {displayTemp(weather.daily.temperature_2m_max[0] ?? 0, fahrenheit)}{" "}
                <span>L: {displayTemp(weather.daily.temperature_2m_min[0] ?? 0, fahrenheit)}</span>
              </p>
            </div>
            <div className="current-weather-art">
              <WeatherIcon code={current.weather_code} size={114} />
            </div>
          </div>
          <div className="sun-times">
            <span>
              <Sunrise size={17} />
              <span>
                Sunrise<strong>{weather.daily.sunrise[0]?.slice(11, 16)}</strong>
              </span>
            </span>
            <div className="sun-path" />
            <span>
              <Sunset size={17} />
              <span>
                Sunset<strong>{weather.daily.sunset[0]?.slice(11, 16)}</strong>
              </span>
            </span>
          </div>
        </section>
        <div className="metrics-grid">
          {metrics.map((metric) => (
            <article className="metric-card panel" key={metric.label}>
              <div className="metric-heading">
                <span>{metric.label}</span>
                <metric.icon size={19} className={metric.tone} />
              </div>
              <div className="metric-value">
                {metric.value}
                <span>{metric.unit}</span>
              </div>
              <p>{metric.detail}</p>
              <div className="metric-sparkline" aria-hidden>
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
              </div>
            </article>
          ))}
        </div>
      </div>

      <div className="intelligence-strip">
        <Link to="/predictions" className="intel-pill panel">
          <FlaskConical size={18} className="text-primary" />
          <div>
            <small>24H ML FORECAST CALIBRATION</small>
            <strong>
              {nextHorizon === undefined
                ? "Inspect Prediction Lab"
                : `${displayTemp(nextHorizon.ml_corrected_temperature_c, fahrenheit)}${fahrenheit ? "F" : "C"} (${nextHorizon.predicted_error_c >= 0 ? "+" : ""}${nextHorizon.predicted_error_c.toFixed(2)}°C corr.)`}
            </strong>
            <span>
              {nextHorizon === undefined
                ? "Held-out model accuracy & SHAP"
                : `90% range: ${displayTemp(nextHorizon.lower_bound_90_c, fahrenheit)}–${displayTemp(nextHorizon.upper_bound_90_c, fahrenheit)} · Rain prob ${nextHorizon.ml_rain_probability_pct}%`}
            </span>
          </div>
          <ArrowUpRight size={16} />
        </Link>

        <Link to="/analytics" className="intel-pill panel">
          <Sparkles size={18} className="weather-sun" />
          <div>
            <small>CLIMATE ANOMALY (VS 1991–2020 ERA5)</small>
            <strong>
              {anomaly !== undefined && anomaly.annual_temp_anomaly_c !== null
                ? `${anomaly.annual_temp_anomaly_c >= 0 ? "+" : ""}${anomaly.annual_temp_anomaly_c.toFixed(2)}°C in ${String(anomaly.target_year)}`
                : "View Historical Baseline"}
            </strong>
            <span>
              {anomaly === undefined
                ? "30-year baseline reanalysis comparison"
                : `${anomaly.isolation_forest_flag.slice(0, 68)}…`}
            </span>
          </div>
          <ArrowUpRight size={16} />
        </Link>
      </div>

      <div className="forecast-grid">
        <ForecastChart weather={weather} />
        <DailyForecast weather={weather} />
      </div>

      <div className="lower-grid">
        <section className="risk-panel panel">
          <div className="panel-heading">
            <div>
              <h2>Climate & risk snapshot</h2>
              <p>Forecast-based estimates · Next 48 hours</p>
            </div>
            <Button variant="ghost" size="icon" asChild title="View risk monitoring">
              <Link to="/risks">
                <ArrowUpRight />
              </Link>
            </Button>
          </div>
          <RiskSummary weather={weather} />
          <div className="risk-note">
            <ShieldCheck size={14} />
            Rule-based estimates, not official weather warnings.
          </div>
        </section>
        <section className="map-panel panel">
          <div className="panel-heading">
            <div>
              <h2>Weather map</h2>
              <p>{place.name} and surrounding region</p>
            </div>
            <Button variant="ghost" size="icon" asChild title="Explore map">
              <Link to="/maps">
                <ArrowUpRight />
              </Link>
            </Button>
          </div>
          <WeatherMap
            place={place}
            compact
            snapshots={mapSnapshots ?? []}
            onSelect={selectPlace}
          />
          <div className="map-caption">
            <span className="legend-dot" />
            Selected location<span>OpenStreetMap</span>
          </div>
        </section>
      </div>

      <div className="ambient-metrics">
        <span>
          <Sun size={16} />
          UV index <strong>{weather.daily.uv_index_max[0]?.toFixed(1)}</strong>
        </span>
        <span>
          <Gauge size={16} />
          Pressure <strong>{Math.round(current.surface_pressure)} hPa</strong>
        </span>
        <span>
          <Eye size={16} />
          Visibility <strong>{((weather.hourly.visibility[0] ?? 0) / 1000).toFixed(1)} km</strong>
        </span>
        <span>
          Source: {weather.source ?? "Open-Meteo"} · {current.time.slice(11, 16)} {weather.timezone}
        </span>
      </div>
    </>
  );
}
