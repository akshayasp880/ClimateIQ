from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_chatbot_conversation_and_tools(client: AsyncClient) -> None:
    conv = await client.post("/api/v1/chat/conversations", json={"title": "Pune test"})
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    msg1 = await client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        json={
            "content": "What is the current weather in Pune and will it rain tomorrow?",
            "context": {"page": "/", "location_name": "Pune", "language": "en"},
        },
    )
    assert msg1.status_code == 200
    body1 = msg1.json()
    assert len(body1["tool_calls"]) >= 1
    assert any(tc["tool_name"] == "get_current_weather" for tc in body1["tool_calls"])
    assert "Pune" in body1["content"]

    msg2 = await client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        json={
            "content": "Explain the ML prediction accuracy",
            "context": {"page": "/predictions", "location_name": "Pune", "language": "en"},
        },
    )
    assert msg2.status_code == 200
    assert any(tc["tool_name"] == "get_ml_prediction" for tc in msg2.json()["tool_calls"])

    detail = await client.get(f"/api/v1/chat/conversations/{conv_id}")
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4

    removed = await client.delete(f"/api/v1/chat/conversations/{conv_id}")
    assert removed.status_code == 200
