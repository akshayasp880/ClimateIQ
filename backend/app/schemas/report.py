from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class ReportCreateRequest(BaseModel):
    location_id: str | None = None
    location_name: str = "Pune"
    latitude: float = 18.5204
    longitude: float = 73.8567
    report_type: str = Field("pdf", pattern="^(pdf|csv)$")
    start_date: date | None = None
    end_date: date | None = None
    include_history: bool = True
    include_ml: bool = True


class ReportOut(BaseModel):
    id: str
    location_id: str
    location_name: str = ""
    report_type: str
    title: str
    filename: str
    start_date: date
    end_date: date
    status: str
    download_url: str
    created_at: datetime
