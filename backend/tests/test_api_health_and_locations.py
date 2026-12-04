from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_and_ready(client: AsyncClient) -> None:
    r_health = await client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_ready = await client.get("/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "ready"

    r_sys = await client.get("/api/v1/system/status")
    assert r_sys.status_code == 200
    assert r_sys.json()["status"] == "operational"


@pytest.mark.asyncio
async def test_auth_register_login_and_preferences(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"name": "Aarav", "email": "aarav@example.com", "password": "StrongPassword123"},
    )
    assert reg.status_code == 201
    token = reg.json()["tokens"]["access_token"]
    refresh = reg.json()["tokens"]["refresh_token"]

    me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "aarav@example.com"

    patch = await client.patch(
        "/api/v1/users/me/preferences",
        headers={"Authorization": f"Bearer {token}"},
        json={"preferred_unit": "fahrenheit", "preferred_language": "mr", "theme": "light"},
    )
    assert patch.status_code == 200
    assert patch.json()["preferred_unit"] == "fahrenheit"
    assert patch.json()["preferred_language"] == "mr"

    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    assert "access_token" in ref.json()


@pytest.mark.asyncio
async def test_saved_locations_crud(client: AsyncClient) -> None:
    saved = await client.get("/api/v1/locations/saved")
    assert saved.status_code == 200
    names = [loc["name"] for loc in saved.json()]
    assert "Pune" in names

    created = await client.post(
        "/api/v1/locations",
        json={
            "name": "Nashik",
            "state": "Maharashtra",
            "country": "India",
            "latitude": 19.9975,
            "longitude": 73.7898,
            "timezone": "Asia/Kolkata",
        },
    )
    assert created.status_code == 201
    loc_id = created.json()["id"]

    deleted = await client.delete(f"/api/v1/locations/{loc_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
