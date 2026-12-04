from __future__ import annotations

import calendar
from datetime import date
from typing import Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.climate import ClimateAnomaly, ClimateRecord
from app.models.location import Location
from app.providers.open_meteo import OpenMeteoClient
from app.schemas.climate import (
    ClimateAnomalyResponse,
    ClimateHistoryResponse,
    ClimateProjectionResponse,
    ClimateTrendsResponse,
    ModelProjectionPoint,
    MonthlyAnomalyItem,
    MonthlyClimatePoint,
    PeriodComparisonPoint,
)

MONTH_NAMES = [calendar.month_abbr[m] for m in range(1, 13)]


async def _ensure_year_records(
    db: AsyncSession, location: Location, start_year: int, end_year: int
) -> List[ClimateRecord]:
    existing = (
        await db.scalars(
            select(ClimateRecord).where(
                and_(
                    ClimateRecord.location_id == location.id,
                    ClimateRecord.year >= start_year,
                    ClimateRecord.year <= end_year,
                )
            )
        )
    ).all()
    existing_pairs = {(r.year, r.month) for r in existing}
    needed_years = [
        y
        for y in range(start_year, end_year + 1)
        if sum(1 for m in range(1, 13) if (y, m) in existing_pairs) < 12
    ]
    if not needed_years:
        return list(existing)

    # Fetch missing span in chunks of at most 15 years to keep Open-Meteo archive fast
    client = OpenMeteoClient()
    today = date.today()
    min_y = min(needed_years)
    max_y = min(max(needed_years), today.year)
    chunk_start = min_y
    while chunk_start <= max_y:
        chunk_end = min(chunk_start + 14, max_y)
        end_str = (
            min(date(chunk_end, 12, 31), today).isoformat()
            if chunk_end == today.year
            else f"{chunk_end}-12-31"
        )
        raw = await client.fetch_archive_daily(
            location.latitude,
            location.longitude,
            f"{chunk_start}-01-01",
            end_str,
            db=db,
        )
        daily = raw.get("daily", {})
        times = daily.get("time") or []
        means = daily.get("temperature_2m_mean") or []
        maxs = daily.get("temperature_2m_max") or []
        mins = daily.get("temperature_2m_min") or []
        rains = daily.get("precipitation_sum") or []

        buckets: Dict[tuple[int, int], Dict[str, List[float]]] = {}
        for idx, d_str in enumerate(times):
            y = int(d_str[:4])
            m = int(d_str[5:7])
            b = buckets.setdefault((y, m), {"mean": [], "max": [], "min": [], "rain": []})
            if idx < len(means) and means[idx] is not None:
                b["mean"].append(float(means[idx]))
            if idx < len(maxs) and maxs[idx] is not None:
                b["max"].append(float(maxs[idx]))
            if idx < len(mins) and mins[idx] is not None:
                b["min"].append(float(mins[idx]))
            if idx < len(rains) and rains[idx] is not None:
                b["rain"].append(float(rains[idx]))

        for (y, m), b in buckets.items():
            if (y, m) in existing_pairs:
                continue
            rec = ClimateRecord(
                location_id=location.id,
                year=y,
                month=m,
                mean_temp=round(float(np.mean(b["mean"])), 2) if b["mean"] else None,
                max_temp=round(float(np.max(b["max"])), 2) if b["max"] else None,
                min_temp=round(float(np.min(b["min"])), 2) if b["min"] else None,
                total_precipitation=round(float(np.sum(b["rain"])), 1),
                source_name="Open-Meteo ERA5 Reanalysis",
                dataset_version="era5-v1",
            )
            db.add(rec)
            existing_pairs.add((y, m))

        await db.commit()
        chunk_start = chunk_end + 1

    refreshed = (
        await db.scalars(
            select(ClimateRecord).where(
                and_(
                    ClimateRecord.location_id == location.id,
                    ClimateRecord.year >= start_year,
                    ClimateRecord.year <= end_year,
                )
            )
        )
    ).all()
    return list(refreshed)


async def get_monthly_history(
    db: AsyncSession, location: Location, year: int
) -> ClimateHistoryResponse:
    records = await _ensure_year_records(db, location, year, year)
    by_month = {r.month: r for r in records if r.year == year}
    series: List[MonthlyClimatePoint] = []
    for m in range(1, 13):
        rec = by_month.get(m)
        series.append(
            MonthlyClimatePoint(
                month=MONTH_NAMES[m - 1],
                month_num=m,
                temperature=round(rec.mean_temp, 1) if rec and rec.mean_temp is not None else None,
                temp_max=round(rec.max_temp, 1) if rec and rec.max_temp is not None else None,
                temp_min=round(rec.min_temp, 1) if rec and rec.min_temp is not None else None,
                rainfall=round(rec.total_precipitation, 1) if rec and rec.total_precipitation is not None else 0.0,
            )
        )
    return ClimateHistoryResponse(
        location_name=location.name,
        latitude=location.latitude,
        longitude=location.longitude,
        year=year,
        source="Open-Meteo ERA5 Reanalysis",
        data_kind="reanalysis",
        note=(
            "Historical reanalysis is a gridded ERA5 model reconstruction, not a direct local "
            "rain-gauge or weather station reading."
        ),
        series=series,
    )


async def get_period_comparison(
    db: AsyncSession,
    location: Location,
    start_a: int = 2010,
    end_a: int = 2015,
    start_b: int = 2020,
    end_b: int = 2025,
) -> ClimateTrendsResponse:
    recs_a = await _ensure_year_records(db, location, start_a, end_a)
    recs_b = await _ensure_year_records(db, location, start_b, end_b)

    monthly_pts: List[PeriodComparisonPoint] = []
    temps_a_all: List[float] = []
    temps_b_all: List[float] = []
    rain_a_yearly: Dict[int, float] = {}
    rain_b_yearly: Dict[int, float] = {}

    for r in recs_a:
        if r.total_precipitation is not None:
            rain_a_yearly[r.year] = rain_a_yearly.get(r.year, 0.0) + r.total_precipitation
    for r in recs_b:
        if r.total_precipitation is not None:
            rain_b_yearly[r.year] = rain_b_yearly.get(r.year, 0.0) + r.total_precipitation

    for m in range(1, 13):
        a_m_temps = [r.mean_temp for r in recs_a if r.month == m and r.mean_temp is not None]
        b_m_temps = [r.mean_temp for r in recs_b if r.month == m and r.mean_temp is not None]
        a_m_rains = [r.total_precipitation for r in recs_a if r.month == m and r.total_precipitation is not None]
        b_m_rains = [r.total_precipitation for r in recs_b if r.month == m and r.total_precipitation is not None]

        ta = round(float(np.mean(a_m_temps)), 2) if a_m_temps else None
        tb = round(float(np.mean(b_m_temps)), 2) if b_m_temps else None
        ra = round(float(np.mean(a_m_rains)), 1) if a_m_rains else 0.0
        rb = round(float(np.mean(b_m_rains)), 1) if b_m_rains else 0.0
        if ta is not None:
            temps_a_all.append(ta)
        if tb is not None:
            temps_b_all.append(tb)

        monthly_pts.append(
            PeriodComparisonPoint(
                month=MONTH_NAMES[m - 1],
                period_a_temp=ta,
                period_b_temp=tb,
                period_a_rain=ra,
                period_b_rain=rb,
                temp_delta=round(tb - ta, 2) if (ta is not None and tb is not None) else None,
                rain_delta=round(rb - ra, 1),
            )
        )

    mean_a = round(float(np.mean(temps_a_all)), 2) if temps_a_all else None
    mean_b = round(float(np.mean(temps_b_all)), 2) if temps_b_all else None
    annual_rain_a = round(float(np.mean(list(rain_a_yearly.values()))), 1) if rain_a_yearly else 0.0
    annual_rain_b = round(float(np.mean(list(rain_b_yearly.values()))), 1) if rain_b_yearly else 0.0
    rain_pct = (
        round(((annual_rain_b - annual_rain_a) / annual_rain_a) * 100.0, 1)
        if annual_rain_a > 0
        else None
    )

    return ClimateTrendsResponse(
        location_name=location.name,
        period_a=f"{start_a}-{end_a}",
        period_b=f"{start_b}-{end_b}",
        period_a_mean_temp=mean_a,
        period_b_mean_temp=mean_b,
        temp_change_c=round(mean_b - mean_a, 2) if (mean_a is not None and mean_b is not None) else None,
        period_a_annual_rain_mm=annual_rain_a,
        period_b_annual_rain_mm=annual_rain_b,
        rain_change_percent=rain_pct,
        monthly_comparison=monthly_pts,
    )


async def calculate_climate_anomalies(
    db: AsyncSession,
    location: Location,
    target_year: int = 2025,
    baseline_start: int = 1991,
    baseline_end: int = 2020,
) -> ClimateAnomalyResponse:
    baseline_recs = await _ensure_year_records(db, location, baseline_start, baseline_end)
    target_recs = await _ensure_year_records(db, location, target_year, target_year)
    target_by_month = {r.month: r for r in target_recs if r.year == target_year}

    monthly_items: List[MonthlyAnomalyItem] = []
    obs_means: List[float] = []
    base_means: List[float] = []
    feature_vectors: List[List[float]] = []

    for m in range(1, 13):
        b_temps = [r.mean_temp for r in baseline_recs if r.month == m and r.mean_temp is not None]
        b_rains = [
            r.total_precipitation
            for r in baseline_recs
            if r.month == m and r.total_precipitation is not None
        ]
        t_rec = target_by_month.get(m)
        obs_t = round(t_rec.mean_temp, 2) if t_rec and t_rec.mean_temp is not None else None
        obs_r = round(t_rec.total_precipitation, 1) if t_rec and t_rec.total_precipitation is not None else 0.0

        base_t = round(float(np.mean(b_temps)), 2) if b_temps else None
        base_t_std = float(np.std(b_temps)) if len(b_temps) > 1 else 1.0
        base_r = round(float(np.mean(b_rains)), 1) if b_rains else 0.0

        anom_t = round(obs_t - base_t, 2) if (obs_t is not None and base_t is not None) else None
        z_score = round(anom_t / max(base_t_std, 0.2), 2) if anom_t is not None else None
        rain_dep = (
            round(((obs_r - base_r) / base_r) * 100.0, 1) if base_r > 5.0 else None
        )

        if obs_t is not None:
            obs_means.append(obs_t)
        if base_t is not None:
            base_means.append(base_t)

        # Build historical distribution vectors for Isolation Forest
        for r in baseline_recs:
            if r.month == m and r.mean_temp is not None and base_t is not None:
                feature_vectors.append(
                    [
                        r.mean_temp - base_t,
                        (r.total_precipitation or 0.0) - base_r,
                    ]
                )

        is_unusual = abs(z_score or 0.0) >= 1.5
        monthly_items.append(
            MonthlyAnomalyItem(
                month=MONTH_NAMES[m - 1],
                month_num=m,
                observed_temp_c=obs_t,
                baseline_temp_c=base_t,
                temp_anomaly_c=anom_t,
                observed_rain_mm=obs_r,
                baseline_rain_mm=base_r,
                rain_departure_pct=rain_dep,
                z_score=z_score,
                is_unusual=is_unusual,
            )
        )

    # Fit IsolationForest on 1991-2020 baseline monthly departures to flag anomalous months
    iso_flag = "Normal variability within 1991-2020 baseline envelope"
    if len(feature_vectors) >= 24:
        iso = IsolationForest(contamination=0.1, random_state=42)
        iso.fit(np.array(feature_vectors))
        target_vecs = [
            [
                item.temp_anomaly_c or 0.0,
                item.observed_rain_mm - item.baseline_rain_mm,
            ]
            for item in monthly_items
            if item.temp_anomaly_c is not None
        ]
        if target_vecs:
            preds = iso.predict(np.array(target_vecs))
            outlier_months = [
                monthly_items[idx].month for idx, p in enumerate(preds) if p == -1
            ]
            if outlier_months:
                for idx, p in enumerate(preds):
                    if p == -1:
                        monthly_items[idx].is_unusual = True
                iso_flag = (
                    f"IsolationForest flagged {len(outlier_months)} unusual month(s) "
                    f"({', '.join(outlier_months)}) outside the {baseline_start}-{baseline_end} distribution."
                )

    annual_obs = round(float(np.mean(obs_means)), 2) if obs_means else None
    annual_base = round(float(np.mean(base_means)), 2) if base_means else None
    annual_anom = (
        round(annual_obs - annual_base, 2)
        if (annual_obs is not None and annual_base is not None)
        else None
    )

    if annual_anom is not None:
        db.add(
            ClimateAnomaly(
                location_id=location.id,
                period_start=date(target_year, 1, 1),
                period_end=date(target_year, 12, 31),
                variable="temperature_2m_mean",
                observed_value=annual_obs or 0.0,
                baseline_value=annual_base or 0.0,
                anomaly_value=annual_anom,
                baseline_period=f"{baseline_start}-{baseline_end}",
                dataset_source="Open-Meteo ERA5 Reanalysis",
            )
        )
        await db.commit()

    direction = "above" if (annual_anom or 0.0) >= 0 else "below"
    summary = (
        f"In {target_year}, {location.name} averaged {annual_obs}°C vs. the "
        f"{baseline_start}-{baseline_end} baseline of {annual_base}°C "
        f"({annual_anom:+.2f}°C {direction} normal)."
        if annual_anom is not None
        else f"Insufficient archive coverage for {target_year} anomaly summary."
    )

    return ClimateAnomalyResponse(
        location_name=location.name,
        target_year=target_year,
        baseline_period=f"{baseline_start}-{baseline_end}",
        dataset_source="Open-Meteo ERA5 Reanalysis",
        annual_observed_mean_c=annual_obs,
        annual_baseline_mean_c=annual_base,
        annual_temp_anomaly_c=annual_anom,
        isolation_forest_flag=iso_flag,
        summary=summary,
        monthly=monthly_items,
    )


async def get_climate_projections(
    db: AsyncSession,
    location: Location,
    start_year: int = 2025,
    end_year: int = 2050,
) -> ClimateProjectionResponse:
    models = ["EC_Earth3P_HR", "MRI_AGCM3_2_S", "CMCC_CM2_VHR4"]
    client = OpenMeteoClient()
    raw = await client.fetch_climate_projections(
        location.latitude,
        location.longitude,
        start_date=f"{start_year}-01-01",
        end_date=f"{end_year}-12-31",
        models=models,
        db=db,
    )
    daily = raw.get("daily", {})
    times = daily.get("time") or []

    temp_by_year: Dict[int, Dict[str, List[float]]] = {}
    rain_by_year: Dict[int, Dict[str, List[float]]] = {}

    for m_name in models:
        t_key = f"temperature_2m_mean_{m_name}"
        r_key = f"precipitation_sum_{m_name}"
        t_vals = daily.get(t_key) or []
        r_vals = daily.get(r_key) or []
        for idx, d_str in enumerate(times):
            yr = int(d_str[:4])
            if idx < len(t_vals) and t_vals[idx] is not None:
                temp_by_year.setdefault(yr, {}).setdefault(m_name, []).append(float(t_vals[idx]))
            if idx < len(r_vals) and r_vals[idx] is not None:
                rain_by_year.setdefault(yr, {}).setdefault(m_name, []).append(float(r_vals[idx]))

    temp_series: List[ModelProjectionPoint] = []
    rain_series: List[ModelProjectionPoint] = []

    for yr in range(start_year, end_year + 1):
        t_models: Dict[str, float | None] = {}
        r_models: Dict[str, float | None] = {}
        for m_name in models:
            tv = temp_by_year.get(yr, {}).get(m_name, [])
            rv = rain_by_year.get(yr, {}).get(m_name, [])
            t_models[m_name] = round(float(np.mean(tv)), 2) if tv else None
            r_models[m_name] = round(float(np.sum(rv)), 1) if rv else None

        valid_t = [v for v in t_models.values() if v is not None]
        valid_r = [v for v in r_models.values() if v is not None]
        temp_series.append(
            ModelProjectionPoint(
                year=yr,
                models=t_models,
                ensemble_mean=round(float(np.mean(valid_t)), 2) if valid_t else None,
                ensemble_min=round(float(np.min(valid_t)), 2) if valid_t else None,
                ensemble_max=round(float(np.max(valid_t)), 2) if valid_t else None,
            )
        )
        rain_series.append(
            ModelProjectionPoint(
                year=yr,
                models=r_models,
                ensemble_mean=round(float(np.mean(valid_r)), 1) if valid_r else None,
                ensemble_min=round(float(np.min(valid_r)), 1) if valid_r else None,
                ensemble_max=round(float(np.max(valid_r)), 1) if valid_r else None,
            )
        )

    return ClimateProjectionResponse(
        location_name=location.name,
        start_year=start_year,
        end_year=end_year,
        models=models,
        limitations=(
            "CMIP6 HighResMIP projections show multi-decadal regional climate scenarios "
            "(20-50 km grid resolution). They describe statistical shifts across models, not "
            "day-specific weather forecasts."
        ),
        temperature_series=temp_series,
        precipitation_series=rain_series,
    )
