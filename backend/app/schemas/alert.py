from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


class AlertItem(BaseModel):
    id: str
    location_id: str
    location_name: str = ""
    provider: str
    official_alert_id: str | None = None
    source_type: str
    category: str
    severity: str
    title: str
    message: str
    issued_at: datetime
    expires_at: datetime
    is_active: bool


class AlertSubscriptionCreate(BaseModel):
    location_id: str
    category: str = Field(..., pattern="^(heat|rain|wind|thunderstorm|all)$")
    min_severity: str = Field("Moderate", pattern="^(Low|Moderate|High)$")
    channel: str = Field("in_app", pattern="^(in_app|email|push)$")


class AlertSubscriptionOut(BaseModel):
    id: str
    location_id: str
    location_name: str = ""
    category: str
    min_severity: str
    channel: str
    is_active: bool
    created_at: datetime


class AlertsResponse(BaseModel):
    location_name: str
    active_alerts: List[AlertItem]
    history: List[AlertItem]
    official_feed_status: str
    official_feed_note: str
