from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel


class RiskItem(BaseModel):
    category: str
    level: str
    value: str
    reason: str
    recommended_action: str
    valid_start: str
    valid_end: str
    source_type: str = "internal_estimate"
    ruleset_version: str = "rules-v1.0"


class AgricultureAdvisoryItem(BaseModel):
    topic: str
    priority: str
    advisory: str
    reason: str
    applicable_window: str


class OfficialWarningFeedStatus(BaseModel):
    provider: str = "India Meteorological Department (IMD)"
    status: str
    message: str
    warnings: List[dict]


class RiskMonitorResponse(BaseModel):
    location_name: str
    latitude: float
    longitude: float
    timezone: str
    forecast_updated_at: str
    risks: List[RiskItem]
    agriculture_advisories: List[AgricultureAdvisoryItem]
    official_feed: OfficialWarningFeedStatus
    generated_at: datetime
