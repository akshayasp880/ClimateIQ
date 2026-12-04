from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_auth_error_cases_and_logout(client: AsyncClient) -> None:
    unauth = await client.get("/api/v1/users/me")
    assert unauth.status_code == 401

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Meera", "email": "meera@example.com", "password": "StrongPassword123"},
    )
    assert reg.status_code == 201

    dup = await client.post(
        "/api/v1/auth/register",
        json={"name": "Meera", "email": "meera@example.com", "password": "StrongPassword123"},
    )
    assert dup.status_code == 400

    login_ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "meera@example.com", "password": "StrongPassword123"},
    )
    assert login_ok.status_code == 200
    assert "access_token" in login_ok.json()["tokens"]

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    assert logout.json()["status"] == "logged_out"


@pytest.mark.asyncio
async def test_weather_and_climate_endpoints(client: AsyncClient) -> None:
    loc_search = await client.get("/api/v1/locations/search?q=Pune")
    assert loc_search.status_code == 200
    assert len(loc_search.json()) >= 1

    cur = await client.get("/api/v1/weather/current?name=Pune")
    assert cur.status_code == 200
    assert cur.json()["location_name"] == "Pune"
    assert len(cur.json()["daily"]["time"]) == 7

    fc = await client.get("/api/v1/weather/forecast?name=Pune")
    assert fc.status_code == 200
    assert len(fc.json()["hourly"]["time"]) >= 24

    comp = await client.get("/api/v1/weather/compare?cities=Pune,Mumbai")
    assert comp.status_code == 200
    assert len(comp.json()["locations"]) == 2

    mp = await client.get("/api/v1/weather/map")
    assert mp.status_code == 200
    assert len(mp.json()) >= 4

    summary = await client.get("/api/v1/weather/summary?name=Pune")
    assert summary.status_code == 200
    assert "risks" in summary.json()
    assert "ml_preview" in summary.json()

    hist = await client.get("/api/v1/climate/history?name=Pune&year=2025")
    assert hist.status_code == 200
    assert len(hist.json()["series"]) == 12

    trends = await client.get(
        "/api/v1/climate/trends?name=Pune&start_a=2010&end_a=2015&start_b=2020&end_b=2025"
    )
    assert trends.status_code == 200
    assert len(trends.json()["monthly_comparison"]) == 12

    anom = await client.get("/api/v1/climate/anomalies?name=Pune&year=2025")
    assert anom.status_code == 200
    assert anom.json()["baseline_period"] == "1991-2020"
    assert len(anom.json()["monthly"]) == 12

    proj = await client.get("/api/v1/climate/projections?name=Pune&start_year=2025&end_year=2035")
    assert proj.status_code == 200
    assert len(proj.json()["temperature_series"]) == 11


@pytest.mark.asyncio
async def test_ml_risk_alert_report_and_multilingual_chat_endpoints(client: AsyncClient) -> None:
    pred_run = await client.post("/api/v1/predictions/run?name=Pune")
    assert pred_run.status_code == 200
    assert pred_run.json()["model_status"] == "ready"
    assert len(pred_run.json()["horizon_predictions"]) == 3

    pred_hist = await client.get("/api/v1/predictions/history?name=Pune")
    assert pred_hist.status_code == 200
    assert len(pred_hist.json()) >= 3

    evals = await client.get("/api/v1/predictions/evaluations?name=Pune")
    assert evals.status_code == 200
    assert len(evals.json()) >= 6

    models = await client.get("/api/v1/models")
    assert models.status_code == 200
    assert len(models.json()) >= 2

    rcur = await client.get("/api/v1/risks/current?name=Pune")
    assert rcur.status_code == 200
    assert len(rcur.json()["risks"]) == 5
    assert rcur.json()["official_feed"]["status"] in ("not_configured", "connected", "unavailable")

    rfc = await client.get("/api/v1/risks/forecast?name=Pune")
    assert rfc.status_code == 200

    rag = await client.get("/api/v1/risks/agriculture?name=Pune")
    assert rag.status_code == 200
    assert len(rag.json()) >= 2

    rhist = await client.get("/api/v1/risks/history?name=Pune")
    assert rhist.status_code == 200
    assert len(rhist.json()) >= 3

    rexp = await client.get("/api/v1/risks/explanations")
    assert rexp.status_code == 200
    assert rexp.json()["ruleset_version"] == "rules-v1.0"

    al = await client.get("/api/v1/alerts?name=Pune")
    assert al.status_code == 200
    al_hist = await client.get("/api/v1/alerts/history?name=Pune")
    assert al_hist.status_code == 200

    # Multilingual & context-aware ClimateBot checks
    conv = await client.post("/api/v1/chat/conversations", json={"title": "Full QA"})
    assert conv.status_code == 201
    cid = conv.json()["id"]

    hi_msg = await client.post(
        f"/api/v1/chat/conversations/{cid}/messages",
        json={
            "content": "कल पुणे में बारिश होगी क्या?",
            "context": {"page": "/", "location_name": "Pune", "language": "hi"},
        },
    )
    assert hi_msg.status_code == 200
    assert len(hi_msg.json()["tool_calls"]) >= 2

    ctx_msg = await client.post(
        f"/api/v1/chat/conversations/{cid}/messages",
        json={
            "content": "Explain this graph",
            "context": {"page": "/analytics", "location_name": "Pune", "year": 2025, "language": "en"},
        },
    )
    assert ctx_msg.status_code == 200
    assert any(t["tool_name"] == "calculate_climate_anomaly" for t in ctx_msg.json()["tool_calls"])

    proj_msg = await client.post(
        f"/api/v1/chat/conversations/{cid}/messages",
        json={
            "content": "What do climate projections say for 2050?",
            "context": {"page": "/analytics", "location_name": "Pune", "language": "en"},
        },
    )
    assert proj_msg.status_code == 200
    assert any(t["tool_name"] == "get_climate_projections" for t in proj_msg.json()["tool_calls"])

    convs = await client.get("/api/v1/chat/conversations")
    assert convs.status_code == 200
    assert any(c["id"] == cid for c in convs.json())

    reps = await client.get("/api/v1/reports")
    assert reps.status_code == 200
