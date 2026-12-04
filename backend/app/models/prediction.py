from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import new_uuid, utcnow


class MLModel(Base):
    __tablename__ = "ml_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    target_variable: Mapped[str] = mapped_column(String(64), nullable=False)
    feature_config: Mapped[dict] = mapped_column(JSON, default=dict)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    evaluation_status: Mapped[str] = mapped_column(String(32), default="evaluated")
    artifact_path: Mapped[str] = mapped_column(String(255), default="")


class MLPrediction(Base):
    __tablename__ = "ml_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    location_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("locations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_variable: Mapped[str] = mapped_column(String(64), nullable=False)
    forecast_horizon_hours: Mapped[int] = mapped_column(Integer, default=24)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    api_baseline_value: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_correction: Mapped[float] = mapped_column(Float, nullable=False)
    corrected_value: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound: Mapped[float] = mapped_column(Float, nullable=False)
    upper_bound: Mapped[float] = mapped_column(Float, nullable=False)
    rain_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    shap_contributions: Mapped[list] = mapped_column(JSON, default=list)
    valid_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    model_version: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    target_variable: Mapped[str] = mapped_column(String(64), nullable=False)
    test_period: Mapped[str] = mapped_column(String(64), nullable=False)
    lead_time_hours: Mapped[int] = mapped_column(Integer, default=24)
    baseline_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brier_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
