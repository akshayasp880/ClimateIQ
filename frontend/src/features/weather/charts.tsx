import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useState } from "react";
import type { ReactElement } from "react";

import { Button } from "@/components/ui/button";

import { useWeatherContext } from "./context";
import { hours } from "./data";
import type {
  ClimateAnomalies,
  ClimateProjections,
  ClimateTrends,
  PredictionLab,
  Weather,
} from "./data";

type Metric = "temperature" | "rain" | "wind";

export function ForecastChart({ weather }: Readonly<{ weather: Weather }>): ReactElement {
  const [metric, setMetric] = useState<Metric>("temperature");
  const { fahrenheit } = useWeatherContext();
  const data = hours(weather).map((hour) => ({
    label: hour.label,
    rain: hour.rain,
    wind: hour.wind,
    temperature: fahrenheit ? (hour.temperature * 9) / 5 + 32 : hour.temperature,
  }));
  return (
    <div className="forecast-panel panel">
      <div className="panel-heading">
        <div>
          <h2>24-hour forecast</h2>
          <p>Weather, one hour at a time</p>
        </div>
        <div className="segmented">
          {(["temperature", "rain", "wind"] satisfies Array<Metric>).map((item) => (
            <Button
              key={item}
              variant="ghost"
              size="sm"
              className={metric === item ? "segment active" : "segment"}
              onClick={() => {
                setMetric(item);
              }}
            >
              {item === "temperature" ? "Temperature" : item === "rain" ? "Rain chance" : "Wind"}
            </Button>
          ))}
        </div>
      </div>
      <div className="chart-legend">
        <span className="legend-dot" />
        {metric === "temperature"
          ? `Temperature (°${fahrenheit ? "F" : "C"})`
          : metric === "rain"
            ? "Precipitation probability (%)"
            : "Wind speed (km/h)"}
        <span className="chart-source">Open-Meteo forecast</span>
      </div>
      <div className="forecast-chart">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ left: -23, right: 10, top: 14, bottom: 0 }}>
            <defs>
              <linearGradient id="forecast-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--primary)" stopOpacity={0.24} />
                <stop offset="100%" stopColor="var(--primary)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 5" />
            <XAxis
              dataKey="label"
              interval={4}
              tickLine={false}
              axisLine={false}
              tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
              dy={10}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              domain={metric === "temperature" ? ["dataMin - 3", "dataMax + 3"] : [0, "auto"]}
              tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
            />
            <Tooltip
              contentStyle={{
                background: "var(--popover)",
                border: "1px solid var(--border)",
                borderRadius: 6,
                color: "var(--foreground)",
              }}
            />
            <Area
              type="monotone"
              dataKey={metric}
              stroke="var(--primary)"
              strokeWidth={2.5}
              fill="url(#forecast-fill)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function HistoryChart({
  data,
  rainfall = false,
}: Readonly<{
  data: ReadonlyArray<Readonly<{ month: string; temperature: number | null; rainfall: number }>>;
  rainfall?: boolean;
}>): ReactElement {
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        {rainfall ? (
          <BarChart data={Array.from(data)}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="month" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
            <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
            <Tooltip
              contentStyle={{
                background: "var(--popover)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            <Bar dataKey="rainfall" fill="var(--primary)" radius={[4, 4, 0, 0]} />
          </BarChart>
        ) : (
          <LineChart data={Array.from(data)}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="month" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
            <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
            <Tooltip
              contentStyle={{
                background: "var(--popover)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            <Line type="monotone" dataKey="temperature" stroke="var(--primary)" strokeWidth={2} />
          </LineChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export function AnomalyChart({ anomalies }: Readonly<{ anomalies: ClimateAnomalies }>): ReactElement {
  const rows = anomalies.monthly.map((item) => ({
    month: item.month,
    anomaly: item.temp_anomaly_c ?? 0,
    unusual: item.is_unusual,
  }));
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="month" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
          <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
          <ReferenceLine y={0} stroke="var(--muted-foreground)" strokeDasharray="3 3" />
          <Tooltip
            contentStyle={{
              background: "var(--popover)",
              borderColor: "var(--border)",
              color: "var(--foreground)",
            }}
          />
          <Bar dataKey="anomaly" name="Anomaly (°C)" radius={[4, 4, 0, 0]}>
            {rows.map((entry) => (
              <Cell
                key={entry.month}
                fill={
                  entry.anomaly >= 0.8
                    ? "var(--danger)"
                    : entry.anomaly >= 0
                      ? "var(--warning)"
                      : "var(--primary)"
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function TrendsComparisonChart({ trends }: Readonly<{ trends: ClimateTrends }>): ReactElement {
  const rows = Array.from(trends.monthly_comparison);
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="month" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
          <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
          <Tooltip
            contentStyle={{
              background: "var(--popover)",
              borderColor: "var(--border)",
              color: "var(--foreground)",
            }}
          />
          <Line
            type="monotone"
            dataKey="period_a_temp"
            name={`${trends.period_a} (°C)`}
            stroke="var(--muted-foreground)"
            strokeWidth={2}
            strokeDasharray="4 4"
          />
          <Line
            type="monotone"
            dataKey="period_b_temp"
            name={`${trends.period_b} (°C)`}
            stroke="var(--primary)"
            strokeWidth={2.5}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ProjectionEnsembleChart({
  projections,
}: Readonly<{ projections: ClimateProjections }>): ReactElement {
  const rows = projections.temperature_series.map((pt) => ({
    year: String(pt.year),
    mean: pt.ensemble_mean,
    min: pt.ensemble_min,
    max: pt.ensemble_max,
  }));
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="year" tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} />
          <YAxis
            domain={["dataMin - 1", "dataMax + 1"]}
            tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
          />
          <Tooltip
            contentStyle={{
              background: "var(--popover)",
              borderColor: "var(--border)",
              color: "var(--foreground)",
            }}
          />
          <Area
            type="monotone"
            dataKey="max"
            name="Model Max (°C)"
            stroke="transparent"
            fill="var(--warning)"
            fillOpacity={0.14}
          />
          <Line
            type="monotone"
            dataKey="min"
            name="Model Min (°C)"
            stroke="var(--muted-foreground)"
            strokeDasharray="3 3"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="mean"
            name="Ensemble Mean (°C)"
            stroke="var(--primary)"
            strokeWidth={2.5}
            dot={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function HeldOutAccuracyChart({ lab }: Readonly<{ lab: PredictionLab }>): ReactElement {
  const rows = lab.held_out_series.slice(-48).map((pt) => ({
    label: pt.timestamp.slice(5, 16).replace("T", " "),
    observed: pt.observed_temp_c,
    api: pt.api_forecast_c,
    ml: pt.ml_corrected_c,
    upper: pt.upper_bound_c,
    lower: pt.lower_bound_c,
  }));
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis
            dataKey="label"
            interval={7}
            tick={{ fill: "var(--muted-foreground)", fontSize: 10 }}
          />
          <YAxis
            domain={["dataMin - 2", "dataMax + 2"]}
            tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
          />
          <Tooltip
            contentStyle={{
              background: "var(--popover)",
              borderColor: "var(--border)",
              color: "var(--foreground)",
            }}
          />
          <Line
            type="monotone"
            dataKey="observed"
            name="Observed ERA5 (°C)"
            stroke="var(--success)"
            strokeWidth={2.5}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="api"
            name="Raw Open-Meteo (°C)"
            stroke="var(--muted-foreground)"
            strokeDasharray="4 4"
            strokeWidth={1.8}
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="ml"
            name="ML Corrected (°C)"
            stroke="var(--primary)"
            strokeWidth={2.2}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ShapAttributionChart({
  features,
}: Readonly<{
  features: ReadonlyArray<
    Readonly<{ label: string; shap_value: number; value: number }>
  >;
}>): ReactElement {
  const rows = Array.from(features);
  return (
    <div className="history-chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ left: 30, right: 20 }}>
          <CartesianGrid horizontal={false} stroke="var(--border)" />
          <XAxis type="number" tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} />
          <YAxis
            type="category"
            dataKey="label"
            width={130}
            tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
          />
          <ReferenceLine x={0} stroke="var(--muted-foreground)" />
          <Tooltip
            contentStyle={{
              background: "var(--popover)",
              borderColor: "var(--border)",
              color: "var(--foreground)",
            }}
          />
          <Bar dataKey="shap_value" name="SHAP (°C)" radius={[0, 4, 4, 0]}>
            {rows.map((item) => (
              <Cell
                key={item.label}
                fill={item.shap_value >= 0 ? "var(--warning)" : "var(--primary)"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
