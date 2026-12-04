import { Suspense, useState } from "react";
import type { ReactElement } from "react";
import { useQuery, useQueryClient, useSuspenseQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  BellOff,
  CloudRain,
  Database,
  Download,
  FileText,
  FlaskConical,
  Info,
  Layers,
  MapPin,
  Plus,
  ShieldCheck,
  Sprout,
  Thermometer,
  Trash2,
  TrendingUp,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

import {
  AnomalyChart,
  ForecastChart,
  HeldOutAccuracyChart,
  HistoryChart,
  ProjectionEnsembleChart,
  ShapAttributionChart,
  TrendsComparisonChart,
} from "./charts";
import { displayTemp, useWeatherContext } from "./context";
import { DailyForecast, RiskSummary, WeatherIcon } from "./dashboard";
import { hours, places } from "./data";
import { WeatherMap } from "./map";
import type { WeatherMapLayer } from "./map";
import {
  alertsQuery,
  anomaliesQuery,
  compareQuery,
  historyQuery,
  mapSnapshotsQuery,
  predictionLabQuery,
  projectionsQuery,
  reportsQuery,
  riskMonitorQuery,
  savedLocationsQuery,
  subscriptionsQuery,
  systemStatusQuery,
  trendsQuery,
  weatherQuery,
} from "./queries";
import {
  createAlertSubscription,
  createBackendReport,
  deleteAlertSubscription,
  removeSavedLocation,
} from "./weather.functions";

export function PageTitle({
  title,
  subtitle,
}: Readonly<{ title: string; subtitle: string }>): ReactElement {
  return (
    <div className="page-title-row">
      <div>
        <div className="eyebrow">CLIMATEIQ INTELLIGENCE</div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
    </div>
  );
}

export function LoadingPanel(): ReactElement {
  return (
    <div className="loading-panel panel">
      <Activity className="pulse" size={24} />
      <p>Fetching climate intelligence…</p>
    </div>
  );
}

export function ForecastPage(): ReactElement {
  const { place, fahrenheit } = useWeatherContext();
  const { data: weather } = useSuspenseQuery(weatherQuery(place));
  const { data: savedCities } = useQuery(savedLocationsQuery());
  const cityPool = savedCities !== undefined && savedCities.length > 0 ? savedCities : places;
  const defaultCompare = cityPool.find((c) => c.name !== place.name)?.name ?? "Mumbai";
  const [comparison, setComparison] = useState(true);
  const [compareCity, setCompareCity] = useState(defaultCompare);

  return (
    <>
      <PageTitle
        title="Weather forecast"
        subtitle={`The next seven days in ${place.name}, hour by hour.`}
      />
      <div className="forecast-grid">
        <ForecastChart weather={weather} />
        <DailyForecast weather={weather} />
      </div>
      <section className="panel forecast-table">
        <div className="panel-heading">
          <div>
            <h2>Hourly conditions</h2>
            <p>Forecast timestamps in {weather.timezone}</p>
          </div>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Conditions</th>
                <th>Temperature</th>
                <th>Rain chance</th>
                <th>Rainfall</th>
                <th>Humidity</th>
                <th>Wind</th>
              </tr>
            </thead>
            <tbody>
              {hours(weather)
                .filter((_, index) => index % 2 === 0)
                .map((hour) => (
                  <tr key={hour.time}>
                    <td>
                      {hour.time.slice(5, 10)} · {hour.label}
                    </td>
                    <td>
                      <WeatherIcon code={hour.code} size={20} />
                    </td>
                    <td>
                      {displayTemp(hour.temperature, fahrenheit)}
                      {fahrenheit ? "F" : "C"}
                    </td>
                    <td>{hour.rain}%</td>
                    <td>{hour.precipitation} mm</td>
                    <td>{hour.humidity}%</td>
                    <td>{hour.wind} km/h</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="comparison-section">
        <div className="section-heading">
          <h2>Multi-city live comparison</h2>
          <div className="toolbar-inline">
            <select
              aria-label="Select comparison city"
              value={compareCity}
              onChange={(event) => {
                setCompareCity(event.target.value);
              }}
            >
              {cityPool
                .filter((c) => c.name !== place.name)
                .map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
            </select>
            <Button
              variant="outline"
              onClick={() => {
                setComparison(!comparison);
              }}
            >
              <MapPin size={16} />
              {comparison ? "Hide comparison" : `Compare ${compareCity}`}
            </Button>
          </div>
        </div>
        {comparison && (
          <Suspense fallback={<LoadingPanel />}>
            <Comparison cities={[place.name, compareCity]} />
          </Suspense>
        )}
      </section>
    </>
  );
}

function Comparison({ cities }: Readonly<{ cities: ReadonlyArray<string> }>): ReactElement {
  const { fahrenheit } = useWeatherContext();
  const { data } = useSuspenseQuery(compareQuery(cities));
  const first = data.locations[0];
  const second = data.locations[1];
  if (first === undefined || second === undefined) {
    return <LoadingPanel />;
  }
  return (
    <div className="table-scroll panel">
      <table>
        <thead>
          <tr>
            <th>Live comparison</th>
            <th>{first.location_name}</th>
            <th>{second.location_name}</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Temperature</td>
            <td>
              {displayTemp(first.temperature_c, fahrenheit)}
              {fahrenheit ? "F" : "C"}
            </td>
            <td>
              {displayTemp(second.temperature_c, fahrenheit)}
              {fahrenheit ? "F" : "C"}
            </td>
          </tr>
          <tr>
            <td>Feels like</td>
            <td>
              {displayTemp(first.feels_like_c, fahrenheit)}
              {fahrenheit ? "F" : "C"}
            </td>
            <td>
              {displayTemp(second.feels_like_c, fahrenheit)}
              {fahrenheit ? "F" : "C"}
            </td>
          </tr>
          <tr>
            <td>Humidity</td>
            <td>{first.humidity_percent}%</td>
            <td>{second.humidity_percent}%</td>
          </tr>
          <tr>
            <td>Rain probability today</td>
            <td>{first.rain_probability_today}%</td>
            <td>{second.rain_probability_today}%</td>
          </tr>
          <tr>
            <td>Wind speed</td>
            <td>{first.wind_speed_kmh} km/h</td>
            <td>{second.wind_speed_kmh} km/h</td>
          </tr>
          <tr>
            <td>Timestamp</td>
            <td>{first.timestamp}</td>
            <td>{second.timestamp}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

type AnalyticsTab = "history" | "anomalies" | "trends" | "projections";

export function AnalyticsPage(): ReactElement {
  const { place } = useWeatherContext();
  const [year, setYear] = useState(2025);
  const [tab, setTab] = useState<AnalyticsTab>("history");

  return (
    <>
      <PageTitle
        title="Climate analytics"
        subtitle={`Long-term ERA5 reanalysis, 1991–2020 baseline anomalies, and CMIP6 projections for ${place.name}.`}
      />
      <div className="analytics-controls">
        <div className="segmented">
          {(
            [
              ["history", "Monthly History"],
              ["anomalies", "1991–2020 Anomalies"],
              ["trends", "Period Comparison"],
              ["projections", "2025–2050 Projections"],
            ] satisfies ReadonlyArray<readonly [AnalyticsTab, string]>
          ).map(([id, label]) => (
            <Button
              key={id}
              variant="ghost"
              size="sm"
              className={tab === id ? "segment active" : "segment"}
              onClick={() => {
                setTab(id);
              }}
            >
              {label}
            </Button>
          ))}
        </div>
        {(tab === "history" || tab === "anomalies") && (
          <label>
            Year
            <select
              value={year}
              onChange={(event) => {
                setYear(Number(event.target.value));
              }}
            >
              {[2025, 2024, 2023, 2022, 2021, 2020, 2015, 2010].map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      <Suspense fallback={<LoadingPanel />}>
        {tab === "history" && <HistoryView year={year} />}
        {tab === "anomalies" && <AnomaliesView year={year} />}
        {tab === "trends" && <TrendsView />}
        {tab === "projections" && <ProjectionsView />}
      </Suspense>
    </>
  );
}

function HistoryView({ year }: Readonly<{ year: number }>): ReactElement {
  const { place } = useWeatherContext();
  const { data } = useSuspenseQuery(historyQuery(place, year));
  return (
    <>
      <div className="analytics-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Monthly average temperature</h2>
              <p>{year} · Degrees Celsius</p>
            </div>
            <Thermometer className="text-primary" size={20} />
          </div>
          <HistoryChart data={data.series} />
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Monthly rainfall</h2>
              <p>{year} · Total precipitation (mm)</p>
            </div>
            <CloudRain className="text-primary" size={20} />
          </div>
          <HistoryChart data={data.series} rainfall />
        </section>
      </div>
      <div className="source-note">
        <Database size={16} />
        {data.note}
      </div>
    </>
  );
}

function AnomaliesView({ year }: Readonly<{ year: number }>): ReactElement {
  const { place } = useWeatherContext();
  const { data } = useSuspenseQuery(anomaliesQuery(place, year));
  return (
    <>
      <div className="prediction-metrics">
        <article className="panel model-metric">
          <Thermometer size={20} className="text-primary" />
          <p>{year} observed mean</p>
          <strong>
            {data.annual_observed_mean_c === null ? "—" : `${data.annual_observed_mean_c}°C`}
          </strong>
          <small>{data.dataset_source}</small>
        </article>
        <article className="panel model-metric">
          <Database size={20} className="text-primary" />
          <p>{data.baseline_period} baseline</p>
          <strong>
            {data.annual_baseline_mean_c === null ? "—" : `${data.annual_baseline_mean_c}°C`}
          </strong>
          <small>30-year climatological normal</small>
        </article>
        <article className="panel model-metric">
          <TrendingUp size={20} className="weather-sun" />
          <p>Annual anomaly</p>
          <strong>
            {data.annual_temp_anomaly_c === null
              ? "—"
              : `${data.annual_temp_anomaly_c >= 0 ? "+" : ""}${data.annual_temp_anomaly_c.toFixed(2)}°C`}
          </strong>
          <small>{data.isolation_forest_flag}</small>
        </article>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Monthly temperature departures vs. {data.baseline_period}</h2>
            <p>{data.summary}</p>
          </div>
        </div>
        <AnomalyChart anomalies={data} />
      </section>
    </>
  );
}

function TrendsView(): ReactElement {
  const { place } = useWeatherContext();
  const [startA, setStartA] = useState(2010);
  const [endA, setEndA] = useState(2015);
  const [startB, setStartB] = useState(2020);
  const [endB, setEndB] = useState(2025);
  const { data } = useSuspenseQuery(trendsQuery(place, startA, endA, startB, endB));

  return (
    <>
      <div className="analytics-controls">
        <span>
          <TrendingUp size={16} />
          Compare 5-year climatological windows
        </span>
        <div className="toolbar-inline">
          <label>
            Baseline
            <select
              value={`${startA}-${endA}`}
              onChange={(event) => {
                const parts = event.target.value.split("-");
                setStartA(Number(parts[0] ?? 2010));
                setEndA(Number(parts[1] ?? 2015));
              }}
            >
              <option value="2000-2005">2000–2005</option>
              <option value="2010-2015">2010–2015</option>
              <option value="2015-2019">2015–2019</option>
            </select>
          </label>
          <label>
            Recent
            <select
              value={`${startB}-${endB}`}
              onChange={(event) => {
                const parts = event.target.value.split("-");
                setStartB(Number(parts[0] ?? 2020));
                setEndB(Number(parts[1] ?? 2025));
              }}
            >
              <option value="2020-2025">2020–2025</option>
              <option value="2016-2020">2016–2020</option>
            </select>
          </label>
        </div>
      </div>
      <div className="prediction-metrics">
        <article className="panel model-metric">
          <p>{data.period_a} mean</p>
          <strong>{data.period_a_mean_temp ?? "—"}°C</strong>
          <small>Rain: {data.period_a_annual_rain_mm} mm/yr</small>
        </article>
        <article className="panel model-metric">
          <p>{data.period_b} mean</p>
          <strong>{data.period_b_mean_temp ?? "—"}°C</strong>
          <small>Rain: {data.period_b_annual_rain_mm} mm/yr</small>
        </article>
        <article className="panel model-metric">
          <p>Period shift</p>
          <strong>
            {data.temp_change_c === null
              ? "—"
              : `${data.temp_change_c >= 0 ? "+" : ""}${data.temp_change_c}°C`}
          </strong>
          <small>
            Rainfall delta:{" "}
            {data.rain_change_percent === null
              ? "—"
              : `${data.rain_change_percent >= 0 ? "+" : ""}${data.rain_change_percent}%`}
          </small>
        </article>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Seasonal temperature curve comparison</h2>
            <p>
              {data.period_a} (dashed) vs. {data.period_b} (solid)
            </p>
          </div>
        </div>
        <TrendsComparisonChart trends={data} />
      </section>
    </>
  );
}

function ProjectionsView(): ReactElement {
  const { place } = useWeatherContext();
  const { data } = useSuspenseQuery(projectionsQuery(place));
  const y2025 = data.temperature_series.find((p) => p.year === 2025);
  const y2050 = data.temperature_series.find((p) => p.year === 2050);

  return (
    <>
      <div className="prediction-metrics">
        <article className="panel model-metric">
          <p>2025 Ensemble Mean</p>
          <strong>{y2025?.ensemble_mean ?? "—"}°C</strong>
          <small>
            Spread: {y2025?.ensemble_min ?? "—"}–{y2025?.ensemble_max ?? "—"}°C
          </small>
        </article>
        <article className="panel model-metric">
          <p>2050 Ensemble Mean</p>
          <strong>{y2050?.ensemble_mean ?? "—"}°C</strong>
          <small>
            Spread: {y2050?.ensemble_min ?? "—"}–{y2050?.ensemble_max ?? "—"}°C
          </small>
        </article>
        <article className="panel model-metric">
          <p>Climate Models</p>
          <strong>{data.models.length} CMIP6</strong>
          <small>{data.models.join(", ")}</small>
        </article>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Multi-model CMIP6 temperature projection (2025–2050)</h2>
            <p>{data.source}</p>
          </div>
        </div>
        <ProjectionEnsembleChart projections={data} />
      </section>
      <div className="source-note">
        <Info size={16} />
        {data.limitations}
      </div>
    </>
  );
}

export function PredictionPage(): ReactElement {
  const { place, fahrenheit } = useWeatherContext();
  const { data: lab } = useSuspenseQuery(predictionLabQuery(place));
  const [selectedHorizonIdx, setSelectedHorizonIdx] = useState(0);

  const activeHorizon = lab.horizon_predictions[selectedHorizonIdx] ?? lab.horizon_predictions[0];
  const tempEvals = lab.evaluations.filter((e) => e.target_variable === "temperature_2m");
  const rainEvals = lab.evaluations.filter((e) => e.target_variable !== "temperature_2m");

  return (
    <>
      <PageTitle
        title="Prediction lab"
        subtitle="Calibrated ML forecast error correction, conformal confidence intervals, and SHAP explainability."
      />
      <div className="lab-status">
        <FlaskConical size={24} />
        <div>
          <h2>
            {lab.model_status === "ready"
              ? `Active models: ${lab.active_temp_model_version} · ${lab.active_rain_model_version}`
              : "ML model awaiting training"}
          </h2>
          <p>{lab.honest_assessment}</p>
        </div>
        <span className="status-badge">
          {lab.model_status === "ready" ? "CHRONOLOGICAL TEST EVALUATED" : "UNAVAILABLE"}
        </span>
      </div>

      {lab.horizon_predictions.length > 0 && (
        <>
          <div className="analytics-controls">
            <span>
              <FlaskConical size={16} />
              Live Forecast Calibration for {place.name}
            </span>
            <div className="segmented">
              {lab.horizon_predictions.map((hp, idx) => (
                <Button
                  key={hp.horizon_hours}
                  variant="ghost"
                  size="sm"
                  className={selectedHorizonIdx === idx ? "segment active" : "segment"}
                  onClick={() => {
                    setSelectedHorizonIdx(idx);
                  }}
                >
                  +{hp.horizon_hours}h Horizon
                </Button>
              ))}
            </div>
          </div>

          {activeHorizon !== undefined && (
            <div className="prediction-metrics">
              <article className="panel model-metric">
                <Thermometer size={20} className="text-muted-foreground" />
                <p>Raw Open-Meteo ({activeHorizon.horizon_hours}h)</p>
                <strong>
                  {displayTemp(activeHorizon.api_temperature_c, fahrenheit)}
                  {fahrenheit ? "F" : "C"}
                </strong>
                <small>{activeHorizon.valid_time}</small>
              </article>
              <article className="panel model-metric">
                <FlaskConical size={20} className="text-primary" />
                <p>ML-Corrected Prediction</p>
                <strong>
                  {displayTemp(activeHorizon.ml_corrected_temperature_c, fahrenheit)}
                  {fahrenheit ? "F" : "C"}
                </strong>
                <small>
                  Predicted residual bias: {activeHorizon.predicted_error_c >= 0 ? "+" : ""}
                  {activeHorizon.predicted_error_c.toFixed(2)}°C
                </small>
              </article>
              <article className="panel model-metric">
                <ShieldCheck size={20} className="text-primary" />
                <p>90% Conformal Interval</p>
                <strong>
                  {displayTemp(activeHorizon.lower_bound_90_c, fahrenheit)}–
                  {displayTemp(activeHorizon.upper_bound_90_c, fahrenheit)}
                  {fahrenheit ? "F" : "C"}
                </strong>
                <small>Calibrated on validation residuals</small>
              </article>
              <article className="panel model-metric">
                <CloudRain size={20} className="text-primary" />
                <p>Two-Stage Rain Model</p>
                <strong>{activeHorizon.ml_rain_probability_pct.toFixed(0)}%</strong>
                <small>
                  Expected conditional rain: {activeHorizon.ml_expected_rain_mm.toFixed(2)} mm (API:{" "}
                  {activeHorizon.api_rain_prob_pct.toFixed(0)}%)
                </small>
              </article>
            </div>
          )}
        </>
      )}

      <div className="analytics-grid">
        {lab.held_out_series.length > 0 && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <h2>Held-out observed vs. API vs. ML (24h lead)</h2>
                <p>
                  Test window {lab.test_period} · Cities: {lab.training_cities.join(", ")}
                </p>
              </div>
            </div>
            <HeldOutAccuracyChart lab={lab} />
          </section>
        )}

        {activeHorizon !== undefined && activeHorizon.shap_top_features.length > 0 && (
          <section className="panel">
            <div className="panel-heading">
              <div>
                <h2>SHAP feature attribution (+{activeHorizon.horizon_hours}h)</h2>
                <p>How each meteorological input shifted the residual correction (°C)</p>
              </div>
            </div>
            <ShapAttributionChart features={activeHorizon.shap_top_features} />
          </section>
        )}
      </div>

      <section className="panel forecast-table">
        <div className="panel-heading">
          <div>
            <h2>Chronological held-out temperature evaluation</h2>
            <p>
              Train: {lab.train_period} · Val: {lab.validation_period} · Test: {lab.test_period}
            </p>
          </div>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Model / Horizon</th>
                <th>Algorithm</th>
                <th>API Baseline MAE</th>
                <th>ML MAE</th>
                <th>Delta</th>
                <th>RMSE (API → ML)</th>
                <th>90% Coverage</th>
                <th>Samples</th>
              </tr>
            </thead>
            <tbody>
              {tempEvals.map((ev, idx) => (
                <tr key={`${ev.algorithm}-${ev.lead_time_hours}-${String(idx)}`}>
                  <td>{ev.model_name}</td>
                  <td>{ev.algorithm}</td>
                  <td>{ev.baseline_mae === null ? "—" : `${ev.baseline_mae.toFixed(3)}°C`}</td>
                  <td>{ev.model_mae === null ? "—" : `${ev.model_mae.toFixed(3)}°C`}</td>
                  <td>
                    {ev.mae_improvement_pct === null
                      ? "—"
                      : `${ev.mae_improvement_pct >= 0 ? "+" : ""}${ev.mae_improvement_pct.toFixed(2)}%`}
                  </td>
                  <td>
                    {ev.baseline_rmse !== null && ev.model_rmse !== null
                      ? `${ev.baseline_rmse.toFixed(3)} → ${ev.model_rmse.toFixed(3)}°C`
                      : "—"}
                  </td>
                  <td>
                    {ev.interval_coverage_90 === null
                      ? "—"
                      : `${(ev.interval_coverage_90 * 100).toFixed(1)}% (±${((ev.interval_mean_width_c ?? 0) / 2).toFixed(2)}°C)`}
                  </td>
                  <td>{ev.sample_count.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {rainEvals.length > 0 && (
        <section className="panel forecast-table">
          <div className="panel-heading">
            <div>
              <h2>Two-stage rainfall model evaluation</h2>
              <p>Stage 1 Rain Occurrence Classification & Stage 2 Conditional Rainfall Amount</p>
            </div>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Stage</th>
                  <th>Algorithm</th>
                  <th>Precision / Recall / F1</th>
                  <th>Brier Score</th>
                  <th>Conditional MAE</th>
                  <th>Samples</th>
                </tr>
              </thead>
              <tbody>
                {rainEvals.map((ev, idx) => (
                  <tr key={`${ev.algorithm}-rain-${String(idx)}`}>
                    <td>{ev.model_name}</td>
                    <td>{ev.algorithm}</td>
                    <td>
                      {ev.precision_score === null
                        ? "—"
                        : `${ev.precision_score.toFixed(3)} / ${ev.recall_score?.toFixed(3) ?? "—"} / ${ev.f1_score?.toFixed(3) ?? "—"}`}
                    </td>
                    <td>{ev.brier_score === null ? "—" : ev.brier_score.toFixed(4)}</td>
                    <td>
                      {ev.model_mae === null
                        ? "—"
                        : `${ev.baseline_mae?.toFixed(3) ?? "—"} → ${ev.model_mae.toFixed(3)} mm`}
                    </td>
                    <td>{ev.sample_count.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="source-note">
        <Info size={16} />
        {lab.data_provenance} SHAP explanations show model attribution rather than physical
        causation.
      </div>
    </>
  );
}

export function RiskPage(): ReactElement {
  const { place } = useWeatherContext();
  const { data: weather } = useSuspenseQuery(weatherQuery(place));
  const { data: monitor } = useSuspenseQuery(riskMonitorQuery(place));

  return (
    <>
      <PageTitle
        title="Risk monitoring & agriculture"
        subtitle={`Weather-informed hazard estimates, smart farming advisories, and official feed status for ${place.name}.`}
      />
      <div className="source-note">
        <ShieldCheck size={18} />
        <span>
          <strong>Official Feed ({monitor.official_feed.provider}):</strong>{" "}
          {monitor.official_feed.message}
        </span>
      </div>

      <RiskSummary weather={weather} detailed />

      <section className="panel forecast-table">
        <div className="panel-heading">
          <div>
            <h2>Smart agriculture & crop advisory</h2>
            <p>Forecast-driven irrigation, heat-stress, and spraying guidance</p>
          </div>
          <Sprout className="text-primary" size={20} />
        </div>
        <div className="ag-grid">
          {monitor.agriculture_advisories.map((adv) => (
            <article key={adv.topic} className={`risk-item ${adv.priority.toLowerCase()}`}>
              <div className="risk-top">
                <Sprout size={18} />
                <span className={`risk-badge ${adv.priority.toLowerCase()}`}>{adv.priority}</span>
              </div>
              <h3>{adv.topic}</h3>
              <p>{adv.advisory}</p>
              <small>{adv.reason}</small>
            </article>
          ))}
        </div>
      </section>

      <section className="risk-methodology">
        <h2>Assessment criteria (Ruleset v1.0)</h2>
        <div className="table-scroll panel">
          <table>
            <thead>
              <tr>
                <th>Category</th>
                <th>Low</th>
                <th>Moderate</th>
                <th>High</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Daily maximum temperature</td>
                <td>Below 32°C</td>
                <td>32–39.9°C</td>
                <td>40°C or above</td>
              </tr>
              <tr>
                <td>Daily rainfall hazard</td>
                <td>Below 20 mm</td>
                <td>20–49.9 mm</td>
                <td>50 mm or above</td>
              </tr>
              <tr>
                <td>Maximum wind</td>
                <td>Below 35 km/h</td>
                <td>35–59.9 km/h</td>
                <td>60 km/h or above</td>
              </tr>
              <tr>
                <td>UV solar exposure</td>
                <td>Below 5.0</td>
                <td>5.0–7.9</td>
                <td>8.0 or above</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          Valid for the next 48 hours · Forecast updated {weather.current.time} ({weather.timezone})
        </p>
      </section>
    </>
  );
}

export function MapsPage(): ReactElement {
  const { place, selectPlace, fahrenheit } = useWeatherContext();
  const { data: weather } = useSuspenseQuery(weatherQuery(place));
  const { data: snapshots } = useQuery(mapSnapshotsQuery());
  const [layer, setLayer] = useState<WeatherMapLayer>("temperature");

  return (
    <>
      <PageTitle
        title="Interactive weather maps"
        subtitle={`Click any city marker or point on the map to inspect live conditions around ${place.name}.`}
      />
      <div className="map-toolbar">
        <div className="segmented">
          {(
            [
              ["location", "Locations"],
              ["temperature", "Temperature"],
              ["rainfall", "Rain Chance"],
              ["wind", "Wind Speed"],
              ["risk", "Risk Level"],
            ] satisfies ReadonlyArray<readonly [WeatherMapLayer, string]>
          ).map(([id, label]) => (
            <Button
              key={id}
              variant="ghost"
              size="sm"
              className={layer === id ? "segment active" : "segment"}
              onClick={() => {
                setLayer(id);
              }}
            >
              <Layers size={13} />
              {label}
            </Button>
          ))}
        </div>
        <span>
          {place.latitude.toFixed(3)}° N · {place.longitude.toFixed(3)}° E
        </span>
      </div>
      <section className="full-map-section">
        <WeatherMap
          place={place}
          onSelect={selectPlace}
          snapshots={snapshots ?? []}
          layer={layer}
        />
        <div className="map-weather-card">
          <WeatherIcon code={weather.current.weather_code} size={32} />
          <div>
            <h2>{place.name}</h2>
            <strong>
              {displayTemp(weather.current.temperature_2m, fahrenheit)}
              {fahrenheit ? "F" : "C"}
            </strong>
            <p>
              {weather.current.relative_humidity_2m}% humidity · {weather.current.wind_speed_10m}{" "}
              km/h wind · {weather.daily.precipitation_probability_max[0] ?? 0}% rain chance
            </p>
          </div>
        </div>
      </section>
      <div className="source-note">
        <Info size={16} />
        Regional city stations plot live Open-Meteo conditions across the selected layer. Click
        anywhere on the map to sample custom coordinates.
      </div>
    </>
  );
}

export function AlertsPage(): ReactElement {
  const { place } = useWeatherContext();
  const client = useQueryClient();
  const { data: bundle } = useSuspenseQuery(alertsQuery(place));
  const { data: subs } = useSuspenseQuery(subscriptionsQuery());
  const { data: savedCities } = useQuery(savedLocationsQuery());
  const cityPool = savedCities !== undefined && savedCities.length > 0 ? savedCities : places;

  const [subCategory, setSubCategory] = useState("rain");
  const [subSeverity, setSubSeverity] = useState("Moderate");
  const [subBusy, setSubBusy] = useState(false);

  const defaultLocId =
    cityPool.find((c) => c.name === place.name)?.id ?? cityPool[0]?.id ?? "";
  const [selectedLocId, setSelectedLocId] = useState(defaultLocId);

  async function handleSubscribe(): Promise<void> {
    const locId = selectedLocId.length > 0 ? selectedLocId : defaultLocId;
    if (locId.length === 0) {
      return;
    }
    setSubBusy(true);
    try {
      await createAlertSubscription({
        locationId: locId,
        category: subCategory,
        minSeverity: subSeverity,
        channel: "in_app",
      });
      await client.invalidateQueries({ queryKey: ["alert-subscriptions"] });
    } finally {
      setSubBusy(false);
    }
  }

  async function handleUnsubscribe(id: string): Promise<void> {
    await deleteAlertSubscription(id);
    await client.invalidateQueries({ queryKey: ["alert-subscriptions"] });
  }

  return (
    <>
      <PageTitle
        title="Alerts & notifications"
        subtitle={`Deduplicated hazard advisories and subscription rules for ${place.name}.`}
      />
      <div className="section-heading">
        <h2>Active forecast advisories</h2>
        <span className="status-badge">{bundle.active_alerts.length} ACTIVE</span>
      </div>

      {bundle.active_alerts.length === 0 ? (
        <div className="empty-state">
          <BellOff size={38} />
          <h2>No elevated forecast risks</h2>
          <p>No ClimateIQ thresholds are exceeded in the next 48 hours for {place.name}.</p>
        </div>
      ) : (
        bundle.active_alerts.map((alert) => (
          <article className={`alert-row panel ${alert.severity.toLowerCase()}`} key={alert.id}>
            <ShieldCheck size={24} />
            <div>
              <h2>{alert.title}</h2>
              <p>{alert.message}</p>
              <small>
                {alert.location_name} · Issued {alert.issued_at.slice(0, 16)} · {alert.provider}
              </small>
            </div>
            <span className={`risk-badge ${alert.severity.toLowerCase()}`}>{alert.severity}</span>
          </article>
        ))
      )}

      <section className="panel forecast-table">
        <div className="panel-heading">
          <div>
            <h2>Alert subscriptions</h2>
            <p>Receive deduplicated in-app alerts when thresholds are crossed</p>
          </div>
          <Bell className="text-primary" size={20} />
        </div>
        <div className="subscription-form">
          <select
            aria-label="Subscription location"
            value={selectedLocId.length > 0 ? selectedLocId : defaultLocId}
            onChange={(event) => {
              setSelectedLocId(event.target.value);
            }}
          >
            {cityPool
              .filter((c) => c.id !== undefined)
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
          </select>
          <select
            aria-label="Alert category"
            value={subCategory}
            onChange={(event) => {
              setSubCategory(event.target.value);
            }}
          >
            <option value="rain">Heavy rainfall</option>
            <option value="heat">Heat stress</option>
            <option value="wind">Strong winds</option>
            <option value="thunderstorm">Thunderstorms</option>
            <option value="all">All categories</option>
          </select>
          <select
            aria-label="Minimum severity"
            value={subSeverity}
            onChange={(event) => {
              setSubSeverity(event.target.value);
            }}
          >
            <option value="Moderate">Moderate & High</option>
            <option value="High">High only</option>
          </select>
          <Button
            onClick={() => {
              void handleSubscribe();
            }}
            disabled={subBusy}
          >
            <Plus size={15} />
            Subscribe
          </Button>
        </div>

        {subs.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Location</th>
                  <th>Category</th>
                  <th>Minimum Severity</th>
                  <th>Channel</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {subs.map((sub) => (
                  <tr key={sub.id}>
                    <td>{sub.location_name}</td>
                    <td>{sub.category}</td>
                    <td>{sub.min_severity}</td>
                    <td>{sub.channel}</td>
                    <td>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label="Remove subscription"
                        onClick={() => {
                          void handleUnsubscribe(sub.id);
                        }}
                      >
                        <Trash2 size={15} />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="source-note">
        <Info size={16} />
        {bundle.official_feed_note}
      </div>
    </>
  );
}

export function ReportsPage(): ReactElement {
  const { place } = useWeatherContext();
  const client = useQueryClient();
  const { data: weather } = useSuspenseQuery(weatherQuery(place));
  const { data: generated } = useSuspenseQuery(reportsQuery());
  const [busyType, setBusyType] = useState<"pdf" | "csv" | null>(null);
  const [includeHistory, setIncludeHistory] = useState(true);
  const [includeMl, setIncludeMl] = useState(true);
  const [status, setStatus] = useState("");

  async function generateAndDownload(reportType: "pdf" | "csv"): Promise<void> {
    setBusyType(reportType);
    setStatus("");
    try {
      const rep = await createBackendReport({
        place,
        reportType,
        includeHistory,
        includeMl,
      });
      await client.invalidateQueries({ queryKey: ["generated-reports"] });
      const link = document.createElement("a");
      link.href = rep.download_url;
      link.download = rep.filename;
      link.click();
      setStatus(`Generated ${rep.filename} on backend and started download.`);
    } catch {
      setStatus("Could not generate the report. Ensure the FastAPI backend is running.");
    } finally {
      setBusyType(null);
    }
  }

  return (
    <>
      <PageTitle
        title="Climate reports"
        subtitle="Generate reproducible backend ReportLab PDF & CSV climate briefings with ML and anomaly context."
      />
      <section className="report-preview">
        <div className="report-title">
          <FileText size={30} className="text-primary" />
          <div>
            <h2>{place.name} · Climate intelligence dossier</h2>
            <p>
              {weather.daily.time[0]} — {weather.daily.time.at(-1)}
            </p>
          </div>
          <Button
            onClick={() => {
              void generateAndDownload("pdf");
            }}
            disabled={busyType !== null}
          >
            <Download />
            {busyType === "pdf" ? "Generating PDF…" : "Download PDF"}
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              void generateAndDownload("csv");
            }}
            disabled={busyType !== null}
          >
            <Download />
            {busyType === "csv" ? "Generating CSV…" : "Export CSV"}
          </Button>
        </div>

        <div className="analytics-controls">
          <label className="setting-switch">
            <Switch checked={includeHistory} onCheckedChange={setIncludeHistory} />
            Include 1991–2020 anomaly analysis
          </label>
          <label className="setting-switch">
            <Switch checked={includeMl} onCheckedChange={setIncludeMl} />
            Include ML calibration & accuracy metrics
          </label>
        </div>

        <div className="report-summary">
          <p>
            Forecast temperature range
            <strong>
              {Math.min(...weather.daily.temperature_2m_min).toFixed(1)}–
              {Math.max(...weather.daily.temperature_2m_max).toFixed(1)}°C
            </strong>
          </p>
          <p>
            7-day total precipitation
            <strong>
              {weather.daily.precipitation_sum.reduce((sum, value) => sum + value, 0).toFixed(1)} mm
            </strong>
          </p>
          <p>
            Data source<strong>Open-Meteo + ClimateIQ ML</strong>
          </p>
        </div>
        <ForecastChart weather={weather} />
        <RiskSummary weather={weather} detailed />
        {status.length > 0 && (
          <p role="status" className="text-primary">
            {status}
          </p>
        )}
      </section>

      {generated.length > 0 && (
        <section className="panel forecast-table">
          <div className="panel-heading">
            <div>
              <h2>Generated report archive</h2>
              <p>Persisted backend reports ready for download</p>
            </div>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Format</th>
                  <th>Date window</th>
                  <th>Created</th>
                  <th>Download</th>
                </tr>
              </thead>
              <tbody>
                {generated.map((rep) => (
                  <tr key={rep.id}>
                    <td>{rep.title}</td>
                    <td>{rep.report_type.toUpperCase()}</td>
                    <td>
                      {rep.start_date} → {rep.end_date}
                    </td>
                    <td>{rep.created_at.slice(0, 16)}</td>
                    <td>
                      <Button variant="outline" size="sm" asChild>
                        <a href={rep.download_url} download={rep.filename}>
                          <Download size={14} />
                          Download
                        </a>
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

export function SettingsPage(): ReactElement {
  const { place, fahrenheit, setFahrenheit, selectPlace, theme, setTheme, language, setLanguage } =
    useWeatherContext();
  const client = useQueryClient();
  const { data: savedCities } = useQuery(savedLocationsQuery());
  const { data: sysHealth } = useQuery(systemStatusQuery());
  const cityPool = savedCities !== undefined && savedCities.length > 0 ? savedCities : places;

  async function handleRemoveCity(id: string): Promise<void> {
    await removeSavedLocation(id);
    await client.invalidateQueries({ queryKey: ["saved-locations"] });
  }

  return (
    <>
      <PageTitle title="Settings" subtitle="Customize units, theme, language, and saved locations." />
      <section className="settings-section">
        <h2>Display & ClimateBot preferences</h2>
        <div className="setting-row">
          <div>
            <h3>Temperature units</h3>
            <p>{fahrenheit ? "Fahrenheit (°F)" : "Celsius (°C)"}</p>
          </div>
          <label className="setting-switch">
            Use Fahrenheit
            <Switch
              checked={fahrenheit}
              onCheckedChange={setFahrenheit}
              aria-label="Use Fahrenheit"
            />
          </label>
        </div>

        <div className="setting-row">
          <div>
            <h3>Color theme</h3>
            <p>{theme === "dark" ? "Dark intelligence theme" : "Light daylight theme"}</p>
          </div>
          <label className="setting-switch">
            Light theme
            <Switch
              checked={theme === "light"}
              onCheckedChange={(checked) => {
                setTheme(checked ? "light" : "dark");
              }}
              aria-label="Light theme"
            />
          </label>
        </div>

        <div className="setting-row">
          <div>
            <h3>ClimateBot language</h3>
            <p>Select preferred response language for ClimateBot.</p>
          </div>
          <select
            aria-label="ClimateBot language"
            value={language}
            onChange={(event) => {
              const val = event.target.value;
              if (val === "en" || val === "hi" || val === "mr") {
                setLanguage(val);
              }
            }}
          >
            <option value="en">English</option>
            <option value="hi">हिन्दी (Hindi)</option>
            <option value="mr">मराठी (Marathi)</option>
          </select>
        </div>

        <div className="setting-row">
          <div>
            <h3>Default workspace location</h3>
            <p>
              {place.name}, {place.country}
            </p>
          </div>
          <select
            aria-label="Select saved location"
            value={place.name}
            onChange={(event) => {
              const next = cityPool.find((item) => item.name === event.target.value);
              if (next !== undefined) {
                selectPlace(next);
              }
            }}
          >
            {!cityPool.some((item) => item.name === place.name) && (
              <option value={place.name}>{place.name}</option>
            )}
            {cityPool.map((item) => (
              <option value={item.name} key={item.name}>
                {item.name}
              </option>
            ))}
          </select>
        </div>

        {savedCities !== undefined && savedCities.length > 0 && (
          <div className="setting-row">
            <div>
              <h3>Saved workspace cities</h3>
              <p>Cities tracked for interactive map overlays & background refresh</p>
            </div>
            <div className="saved-chips">
              {savedCities.map((city) => (
                <span key={city.id ?? city.name} className="saved-chip">
                  {city.name}
                  {city.id !== undefined && city.name !== "Pune" && (
                    <button
                      type="button"
                      aria-label={`Remove ${city.name}`}
                      onClick={() => {
                        if (city.id !== undefined) {
                          void handleRemoveCity(city.id);
                        }
                      }}
                    >
                      ×
                    </button>
                  )}
                </span>
              ))}
            </div>
          </div>
        )}

        <div className="setting-row">
          <div>
            <h3>Backend & ML engine diagnostics</h3>
            <p>
              {sysHealth === undefined
                ? "Checking backend health…"
                : `DB: ${sysHealth.database} · ML: ${sysHealth.ml_engine.temp_model ?? "N/A"} · Bot: ${sysHealth.climatebot_mode} · IMD: ${sysHealth.imd_feed_status}`}
            </p>
          </div>
          <span className="status-badge">
            {sysHealth === undefined ? "CHECKING" : sysHealth.status.toUpperCase()}
          </span>
        </div>
      </section>
    </>
  );
}
