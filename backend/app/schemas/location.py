from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class LocationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    state: str = Field("", max_length=120)
    country: str = Field("", max_length=120)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    timezone: str = Field("auto", max_length=64)
    is_default: bool = False


class LocationSearchItem(BaseModel):
    name: str
    state: str = ""
    country: str = ""
    latitude: float
    longitude: float
    timezone: str = "UTC"


class LocationOut(BaseModel):
    id: str
    name: str
    state: str
    country: str
    latitude: float
    longitude: float
    timezone: str
    is_default: bool = False
    created_at: datetime | None = None
