from __future__ import annotations

from typing import Any, Dict, List

import httpx

from app.config import get_settings


class IMDProvider:
    """India Meteorological Department (IMD) official warning adapter."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def fetch_district_warnings(self, location_name: str) -> Dict[str, Any]:
        base = self.settings.imd_api_base_url.strip()
        if not base:
            return {
                "provider": "India Meteorological Department (IMD)",
                "status": "not_configured",
                "message": (
                    "Official IMD warning feed is not configured (set IMD_API_BASE_URL after "
                    "registering on api.imd.gov.in). Rule-based estimates below are internal "
                    "ClimateIQ indicators and not official government warnings."
                ),
                "warnings": [],
            }

        headers: Dict[str, str] = {}
        if self.settings.imd_api_key:
            headers["Authorization"] = f"Bearer {self.settings.imd_api_key}"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{base.rstrip('/')}/api/warnings",
                    params={"district": location_name},
                    headers=headers,
                )
                resp.raise_for_status()
                payload = resp.json()
                items: List[Dict[str, Any]] = (
                    payload if isinstance(payload, list) else payload.get("warnings", [])
                )
                return {
                    "provider": "India Meteorological Department (IMD)",
                    "status": "connected",
                    "message": f"Official IMD warnings retrieved for {location_name}.",
                    "warnings": items,
                }
        except Exception as exc:
            return {
                "provider": "India Meteorological Department (IMD)",
                "status": "unavailable",
                "message": f"Official IMD feed could not be reached ({type(exc).__name__}).",
                "warnings": [],
            }
