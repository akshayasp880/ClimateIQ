from __future__ import annotations

from typing import List

from pydantic import BaseModel


class MonthlyClimatePoint(BaseModel):
    month: str
    month_num: int
    temperature: float | None
    temp_max: float | None
    temp_min: float | None
    rainfall: float


class ClimateHistoryResponse(BaseModel):
    location_name: str
    latitude: float
    longitude: float
    year: int
    aggregation: str = "monthly"
    source: str = "Open-Meteo ERA5 Reanalysis"
    data_kind: str = "reanalysis"
    note: str
    series: List[MonthlyClimatePoint]


class PeriodComparisonPoint(BaseModel):
    month: str
    period_a_temp: float | None
    period_b_temp: float | None
    period_a_rain: float
    period_b_rain: float
    temp_delta: float | None
    rain_delta: float


class ClimateTrendsResponse(BaseModel):
    location_name: str
    period_a: str
    period_b: str
    period_a_mean_temp: float | None
    period_b_mean_temp: float | None
    temp_change_c: float | None
    period_a_annual_rain_mm: float
    period_b_annual_rain_mm: float
    rain_change_percent: float | None
    source: str = "Open-Meteo ERA5 Reanalysis"
    monthly_comparison: List[PeriodComparisonPoint]


class MonthlyAnomalyItem(BaseModel):
    month: str
    month_num: int
    observed_temp_c: float | None
    baseline_temp_c: float | None
    temp_anomaly_c: float | None
    observed_rain_mm: float
    baseline_rain_mm: float
    rain_departure_pct: float | None
    z_score: float | None
    is_unusual: bool = False


class ClimateAnomalyResponse(BaseModel):
    location_name: str
    target_year: int
    baseline_period: str = "1991-2020"
    dataset_source: str = "Open-Meteo ERA5 Reanalysis"
    annual_observed_mean_c: float | None
    annual_baseline_mean_c: float | None
    annual_temp_anomaly_c: float | None
    isolation_forest_flag: str
    summary: str
    monthly: List[MonthlyAnomalyItem]


class ModelProjectionPoint(BaseModel):
    year: int
    models: dict[str, float | None]
    ensemble_mean: float | None
    ensemble_min: float | None
    ensemble_max: float | None


class ClimateProjectionResponse(BaseModel):
    location_name: str
    start_year: int
    end_year: int
    models: List[str]
    source: str = "Open-Meteo CMIP6 Climate API"
    limitations: str
    temperature_series: List[ModelProjectionPoint]
    precipitation_series: List[ModelProjectionPoint]
