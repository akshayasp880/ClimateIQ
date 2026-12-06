from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.database import get_db
from app.models.user import User
from app.schemas.alert import (
    AlertItem,
    AlertSubscriptionCreate,
    AlertSubscriptionOut,
    AlertsResponse,
)
from app.services.alert_service import (
    create_subscription,
    delete_subscription,
    list_subscriptions,
    sync_and_get_alerts,
)
from app.services.location_service import resolve_location
from app.services.weather_service import get_weather_for_location

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=AlertsResponse)
async def alerts(
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    db: AsyncSession = Depends(get_db),
) -> AlertsResponse:
    loc = await resolve_location(
        db, location_id=location_id, name=name, latitude=latitude, longitude=longitude
    )
    try:
        weather, _ = await get_weather_for_location(db, loc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc
    return await sync_and_get_alerts(db, loc, weather)


@router.get("/history", response_model=List[AlertItem])
async def alert_history(
    location_id: str | None = None,
    name: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> List[AlertItem]:
    loc = await resolve_location(db, location_id=location_id, name=name)
    try:
        weather, _ = await get_weather_for_location(db, loc)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Weather data is temporarily unavailable: {exc}",
        ) from exc
    res = await sync_and_get_alerts(db, loc, weather)
    return [*res.active_alerts, *res.history]


@router.get("/subscriptions", response_model=List[AlertSubscriptionOut])
async def get_subs(
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> List[AlertSubscriptionOut]:
    return await list_subscriptions(db, user_id=user.id if user else None)


@router.post(
    "/subscriptions",
    response_model=AlertSubscriptionOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_sub(
    payload: AlertSubscriptionCreate,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> AlertSubscriptionOut:
    try:
        return await create_subscription(db, payload, user_id=user.id if user else None)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/subscriptions/{sub_id}")
async def remove_sub(sub_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    ok = await delete_subscription(db, sub_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    return {"deleted": True, "id": sub_id}
