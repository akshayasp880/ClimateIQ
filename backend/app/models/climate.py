from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import new_uuid, utcnow


class ClimateRecord(Base):
    __tablename__ = "climate_records"
    __table_args__ = (
        UniqueConstraint("location_id", "year", "month", "source_name", name="uq_climate_loc_ym_src"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    location_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    mean_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_precipitation: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_name: Mapped[str] = mapped_column(String(80), default="Open-Meteo ERA5 Reanalysis")
    dataset_version: Mapped[str] = mapped_column(String(32), default="era5-v1")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ClimateAnomaly(Base):
    __tablename__ = "climate_anomalies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    location_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    variable: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_value: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_value: Mapped[float] = mapped_column(Float, nullable=False)
    anomaly_value: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_period: Mapped[str] = mapped_column(String(32), default="1991-2020")
    dataset_source: Mapped[str] = mapped_column(String(80), default="Open-Meteo ERA5 Reanalysis")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
