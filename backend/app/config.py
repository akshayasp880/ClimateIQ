from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Centralized configuration loaded from environment variables."""

    app_name: str = "ClimateIQ"
    app_env: str = "development"
    app_debug: bool = False

    database_url: str = f"sqlite+aiosqlite:///{(BACKEND_ROOT / 'climateiq.db').as_posix()}"

    secret_key: str = "climateiq-local-dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    cors_origins: str = (
        "http://localhost:3000,http://localhost:5173,"
        "http://127.0.0.1:3000,http://127.0.0.1:5173"
    )

    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    open_meteo_previous_runs_url: str = "https://previous-runs-api.open-meteo.com/v1/forecast"
    open_meteo_climate_url: str = "https://climate-api.open-meteo.com/v1/climate"

    imd_api_base_url: str = ""
    imd_api_key: str = ""

    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"

    ml_artifacts_dir: str = str(PROJECT_ROOT / "ml" / "models")
    ml_evaluation_file: str = str(PROJECT_ROOT / "ml" / "evaluation" / "evaluation_report.json")
    reports_dir: str = str(BACKEND_ROOT / "generated_reports")

    scheduler_enabled: bool = True
    weather_sync_interval_minutes: int = 30
    forecast_cache_ttl_seconds: int = 1800
    climate_cache_ttl_seconds: int = 3600

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def ml_dir_path(self) -> Path:
        p = Path(self.ml_artifacts_dir)
        return p if p.is_absolute() else (BACKEND_ROOT / p).resolve()

    @property
    def ml_eval_path(self) -> Path:
        p = Path(self.ml_evaluation_file)
        return p if p.is_absolute() else (BACKEND_ROOT / p).resolve()

    @property
    def reports_dir_path(self) -> Path:
        p = Path(self.reports_dir)
        return p if p.is_absolute() else (BACKEND_ROOT / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
