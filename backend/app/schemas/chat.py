from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field


class DashboardPageContext(BaseModel):
    page: str = "/"
    location_name: str = "Pune"
    latitude: float | None = None
    longitude: float | None = None
    metric: str | None = None
    year: int | None = None
    date_range: Dict[str, str] | None = None
    chart_id: str | None = None
    language: Literal["en", "hi", "mr"] = "en"


class ChatMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    context: DashboardPageContext | None = None


class ToolCallTrace(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    status: str
    result_summary: str
    duration_ms: float


class StructuredBlock(BaseModel):
    block_type: Literal["comparison_cards", "metric_cards", "table", "chart", "risk_badges", "sources"]
    title: str = ""
    data: Any


class ChatMessageOut(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    message_type: str = "structured"
    structured_blocks: List[StructuredBlock] = Field(default_factory=list)
    tool_calls: List[ToolCallTrace] = Field(default_factory=list)
    created_at: datetime


class ChatConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ChatConversationDetail(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageOut]
