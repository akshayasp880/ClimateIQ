from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.location import Location
from app.models.operations import GeneratedReport
from app.schemas.climate import ClimateAnomalyResponse
from app.schemas.prediction import PredictionLabResponse
from app.schemas.report import ReportCreateRequest, ReportOut
from app.schemas.weather import NormalizedWeatherResponse
from app.services.risk_service import build_agriculture_advisories, evaluate_weather_risks


def _to_report_out(rep: GeneratedReport, location_name: str) -> ReportOut:
    return ReportOut(
        id=rep.id,
        location_id=rep.location_id,
        location_name=location_name,
        report_type=rep.report_type,
        title=rep.title,
        filename=rep.filename,
        start_date=rep.start_date,
        end_date=rep.end_date,
        status=rep.status,
        download_url=f"/api/v1/reports/{rep.id}/download",
        created_at=rep.created_at,
    )


def _write_csv_report(
    dest: Path,
    location: Location,
    weather: NormalizedWeatherResponse,
    anomaly: ClimateAnomalyResponse | None,
    ml_lab: PredictionLabResponse | None,
) -> None:
    buf = io.StringIO()
    buf.write(f"# ClimateIQ Intelligence Report - {location.name}, {location.country}\n")
    buf.write(
        f"# Coordinates: {location.latitude:.4f}, {location.longitude:.4f} | Timezone: {weather.timezone}\n"
    )
    buf.write(f"# Source: {weather.source} | Updated: {weather.current.time}\n")
    if anomaly and anomaly.annual_temp_anomaly_c is not None:
        buf.write(f"# Historical Anomaly ({anomaly.baseline_period}): {anomaly.summary}\n")
    if ml_lab and ml_lab.evaluations:
        ev = ml_lab.evaluations[0]
        buf.write(
            f"# ML Calibration ({ev.model_version}, {ev.algorithm}): "
            f"API MAE={ev.baseline_mae}C vs ML MAE={ev.model_mae}C\n"
        )

    writer = csv.writer(buf)
    writer.writerow(
        [
            "date",
            "max_temperature_c",
            "min_temperature_c",
            "rain_probability_percent",
            "rainfall_mm",
            "max_wind_kmh",
            "uv_index_max",
        ]
    )
    for idx, d in enumerate(weather.daily.time):
        writer.writerow(
            [
                d,
                weather.daily.temperature_2m_max[idx],
                weather.daily.temperature_2m_min[idx],
                weather.daily.precipitation_probability_max[idx],
                weather.daily.precipitation_sum[idx],
                weather.daily.wind_speed_10m_max[idx],
                weather.daily.uv_index_max[idx],
            ]
        )
    dest.write_text(buf.getvalue(), encoding="utf-8")


def _write_pdf_report(
    dest: Path,
    location: Location,
    weather: NormalizedWeatherResponse,
    anomaly: ClimateAnomalyResponse | None,
    ml_lab: PredictionLabResponse | None,
) -> None:
    doc = SimpleDocTemplate(
        str(dest),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CIQTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0F172A")
    )
    h2_style = ParagraphStyle(
        "CIQH2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, textColor=colors.HexColor("#0369A1")
    )
    body = ParagraphStyle("CIQBody", parent=styles["Normal"], fontSize=9.5, leading=13)
    muted = ParagraphStyle(
        "CIQMuted", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#475569")
    )

    story = []
    story.append(Paragraph(f"ClimateIQ Weather & Climate Intelligence Report", title_style))
    story.append(
        Paragraph(
            f"<b>Location:</b> {location.name}, {location.country} "
            f"({location.latitude:.3f}, {location.longitude:.3f}) &nbsp;|&nbsp; "
            f"<b>Timezone:</b> {weather.timezone}<br/>"
            f"<b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} &nbsp;|&nbsp; "
            f"<b>Forecast Timestamp:</b> {weather.current.time}",
            muted,
        )
    )
    story.append(Spacer(1, 8))

    # Current conditions summary
    story.append(Paragraph("1. Current Conditions & 7-Day Forecast", h2_style))
    story.append(
        Paragraph(
            f"Current temperature: <b>{weather.current.temperature_2m:.1f}°C</b> "
            f"(feels like {weather.current.apparent_temperature:.1f}°C) &nbsp;|&nbsp; "
            f"Humidity: <b>{weather.current.relative_humidity_2m:.0f}%</b> &nbsp;|&nbsp; "
            f"Wind: <b>{weather.current.wind_speed_10m:.1f} km/h</b> &nbsp;|&nbsp; "
            f"Pressure: <b>{weather.current.surface_pressure:.0f} hPa</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))

    forecast_rows = [["Date", "Min (°C)", "Max (°C)", "Rain Prob", "Rain (mm)", "Max Wind"]]
    for idx, d in enumerate(weather.daily.time):
        forecast_rows.append(
            [
                d,
                f"{weather.daily.temperature_2m_min[idx]:.1f}",
                f"{weather.daily.temperature_2m_max[idx]:.1f}",
                f"{weather.daily.precipitation_probability_max[idx]:.0f}%",
                f"{weather.daily.precipitation_sum[idx]:.1f}",
                f"{weather.daily.wind_speed_10m_max[idx]:.1f} km/h",
            ]
        )
    ftable = Table(forecast_rows, repeatRows=1, hAlign="LEFT")
    ftable.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ftable)

    # Risk & Agriculture Section
    story.append(Paragraph("2. Climate Risk Estimates & Agricultural Advisories", h2_style))
    risks = evaluate_weather_risks(weather)
    risk_rows = [["Category", "Level", "Peak Value", "Guidance"]]
    for r in risks:
        risk_rows.append([r.category, r.level, r.value, r.recommended_action[:75]])
    rtable = Table(risk_rows, repeatRows=1, hAlign="LEFT", colWidths=[34 * mm, 20 * mm, 28 * mm, 88 * mm])
    rtable.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(rtable)
    story.append(Spacer(1, 6))
    for adv in build_agriculture_advisories(weather):
        story.append(Paragraph(f"• <b>{adv.topic} ({adv.priority}):</b> {adv.advisory} <i>({adv.reason})</i>", body))

    # Historical Anomaly Section
    if anomaly is not None:
        story.append(Paragraph("3. Historical Climate Anomaly Analysis", h2_style))
        story.append(Paragraph(anomaly.summary, body))
        story.append(Paragraph(f"Outlier Check: {anomaly.isolation_forest_flag}", muted))

    # ML Evaluation Section
    if ml_lab is not None:
        story.append(Paragraph("4. ML Forecast Correction & Held-Out Accuracy", h2_style))
        story.append(Paragraph(ml_lab.honest_assessment, body))
        if ml_lab.horizon_predictions:
            hp = ml_lab.horizon_predictions[0]
            story.append(
                Paragraph(
                    f"Next-horizon ({hp.horizon_hours}h) API Forecast: <b>{hp.api_temperature_c:.1f}°C</b> → "
                    f"ML-Corrected: <b>{hp.ml_corrected_temperature_c:.1f}°C</b> "
                    f"(90% interval: {hp.lower_bound_90_c:.1f}–{hp.upper_bound_90_c:.1f}°C) | "
                    f"ML Rain Prob: <b>{hp.ml_rain_probability_pct:.0f}%</b>",
                    body,
                )
            )

    story.append(Paragraph("5. Data Sources & Limitations", h2_style))
    story.append(
        Paragraph(
            "Weather forecasts and historical ERA5 reanalysis are sourced from Open-Meteo (CC BY 4.0). "
            "Rule-based risk scores are internal ClimateIQ indicators and do not replace official "
            "IMD or government meteorological warnings. Reanalysis grids represent ~11–25 km spatial "
            "averages rather than point weather-station gauges.",
            muted,
        )
    )
    doc.build(story)


async def generate_report(
    db: AsyncSession,
    location: Location,
    req: ReportCreateRequest,
    weather: NormalizedWeatherResponse,
    anomaly: ClimateAnomalyResponse | None = None,
    ml_lab: PredictionLabResponse | None = None,
    user_id: str | None = None,
) -> ReportOut:
    settings = get_settings()
    settings.reports_dir_path.mkdir(parents=True, exist_ok=True)

    rep_id = str(uuid.uuid4())
    slug = "".join(c if c.isalnum() else "-" for c in location.name.lower()).strip("-")
    ext = "pdf" if req.report_type == "pdf" else "csv"
    filename = f"climateiq-{slug}-{rep_id[:8]}.{ext}"
    dest = settings.reports_dir_path / filename

    if ext == "pdf":
        _write_pdf_report(dest, location, weather, anomaly, ml_lab)
    else:
        _write_csv_report(dest, location, weather, anomaly, ml_lab)

    start_d = req.start_date or (
        date.fromisoformat(weather.daily.time[0]) if weather.daily.time else date.today()
    )
    end_d = req.end_date or (
        date.fromisoformat(weather.daily.time[-1]) if weather.daily.time else date.today()
    )

    record = GeneratedReport(
        id=rep_id,
        user_id=user_id,
        location_id=location.id,
        report_type=ext,
        title=f"{location.name} Weather & Climate Report ({ext.upper()})",
        start_date=start_d,
        end_date=end_d,
        file_path=str(dest),
        filename=filename,
        status="completed",
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _to_report_out(record, location.name)


async def list_reports(db: AsyncSession, limit: int = 20) -> List[ReportOut]:
    rows = (
        await db.scalars(
            select(GeneratedReport).order_by(desc(GeneratedReport.created_at)).limit(limit)
        )
    ).all()
    out: List[ReportOut] = []
    for r in rows:
        loc = await db.scalar(select(Location).where(Location.id == r.location_id))
        out.append(_to_report_out(r, loc.name if loc else "Unknown"))
    return out
