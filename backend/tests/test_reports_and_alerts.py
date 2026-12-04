from __future__ import annotations

from pathlib import Path

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_alert_subscriptions_and_pdf_csv_reports(client: AsyncClient) -> None:
    saved = await client.get("/api/v1/locations/saved")
    pune_id = saved.json()[0]["id"]

    sub = await client.post(
        "/api/v1/alerts/subscriptions",
        json={"location_id": pune_id, "category": "rain", "min_severity": "Moderate", "channel": "in_app"},
    )
    assert sub.status_code == 201
    sub_id = sub.json()["id"]

    subs = await client.get("/api/v1/alerts/subscriptions")
    assert any(s["id"] == sub_id for s in subs.json())

    del_sub = await client.delete(f"/api/v1/alerts/subscriptions/{sub_id}")
    assert del_sub.status_code == 200

    rep_pdf = await client.post(
        "/api/v1/reports",
        json={
            "location_id": pune_id,
            "location_name": "Pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "report_type": "pdf",
            "include_history": False,
            "include_ml": True,
        },
    )
    assert rep_pdf.status_code == 201
    dl_pdf = await client.get(rep_pdf.json()["download_url"])
    assert dl_pdf.status_code == 200
    assert dl_pdf.content[:4] == b"%PDF"

    rep_csv = await client.post(
        "/api/v1/reports",
        json={
            "location_id": pune_id,
            "location_name": "Pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "report_type": "csv",
            "include_history": False,
            "include_ml": True,
        },
    )
    assert rep_csv.status_code == 201
    dl_csv = await client.get(rep_csv.json()["download_url"])
    assert dl_csv.status_code == 200
    assert b"ClimateIQ Intelligence Report" in dl_csv.content
