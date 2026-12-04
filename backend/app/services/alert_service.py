from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location
from app.models.risk import Alert, AlertSubscription
from app.providers.imd import IMDProvider
from app.schemas.alert import (
    AlertItem,
    AlertSubscriptionCreate,
    AlertSubscriptionOut,
    AlertsResponse,
)
from app.schemas.weather import NormalizedWeatherResponse
from app.services.risk_service import evaluate_weather_risks


def _alert_to_schema(alert: Alert, location_name: str) -> AlertItem:
    return AlertItem(
        id=alert.id,
        location_id=alert.location_id,
        location_name=location_name,
        provider=alert.provider,
        official_alert_id=alert.official_alert_id,
        source_type=alert.source_type,
        category=alert.category,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        issued_at=alert.issued_at,
        expires_at=alert.expires_at,
        is_active=alert.is_active,
    )


async def sync_and_get_alerts(
    db: AsyncSession, location: Location, weather: NormalizedWeatherResponse
) -> AlertsResponse:
    now = datetime.now(timezone.utc)
    day_key = weather.current.time[:10] if weather.current.time else now.date().isoformat()
    risk_items = evaluate_weather_risks(weather)

    # Deduplicate rule-based forecast advisories per location/category/severity/day
    elevated = [r for r in risk_items if r.level in ("Moderate", "High")]
    active_keys: set[str] = set()
    for item in elevated:
        dedup_key = f"{location.id}:{item.category.lower()}:{item.level.lower()}:{day_key}"
        active_keys.add(dedup_key)
        existing = await db.scalar(select(Alert).where(Alert.dedup_key == dedup_key))
        if existing is None:
            db.add(
                Alert(
                    location_id=location.id,
                    provider="ClimateIQ Rule Engine",
                    source_type="internal_estimate",
                    category=item.category,
                    severity=item.level,
                    title=f"{item.level} {item.category} advisory for {location.name}",
                    message=f"{item.reason} {item.recommended_action}",
                    dedup_key=dedup_key,
                    issued_at=now,
                    expires_at=now + timedelta(hours=48),
                    is_active=True,
                )
            )

    # Mark stale alerts for this location whose condition cleared as inactive
    all_loc_alerts = (
        await db.scalars(
            select(Alert)
            .where(Alert.location_id == location.id)
            .order_by(desc(Alert.issued_at))
            .limit(40)
        )
    ).all()
    for al in all_loc_alerts:
        if al.source_type == "internal_estimate" and al.dedup_key not in active_keys:
            exp = al.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= now:
                al.is_active = False

    await db.commit()

    refreshed = (
        await db.scalars(
            select(Alert)
            .where(Alert.location_id == location.id)
            .order_by(desc(Alert.issued_at))
            .limit(30)
        )
    ).all()

    active_out: List[AlertItem] = []
    history_out: List[AlertItem] = []
    for al in refreshed:
        schema_item = _alert_to_schema(al, location.name)
        if al.is_active and al.dedup_key in active_keys:
            active_out.append(schema_item)
        else:
            history_out.append(schema_item)

    imd = IMDProvider()
    official = await imd.fetch_district_warnings(location.name)
    return AlertsResponse(
        location_name=location.name,
        active_alerts=active_out,
        history=history_out,
        official_feed_status=str(official["status"]),
        official_feed_note=str(official["message"]),
    )


async def list_subscriptions(
    db: AsyncSession, user_id: str | None = None
) -> List[AlertSubscriptionOut]:
    stmt = select(AlertSubscription).where(AlertSubscription.is_active.is_(True))
    if user_id:
        stmt = stmt.where(AlertSubscription.user_id == user_id)
    rows = (await db.scalars(stmt.order_by(desc(AlertSubscription.created_at)))).all()
    out: List[AlertSubscriptionOut] = []
    for sub in rows:
        loc = await db.scalar(select(Location).where(Location.id == sub.location_id))
        out.append(
            AlertSubscriptionOut(
                id=sub.id,
                location_id=sub.location_id,
                location_name=loc.name if loc else "Unknown",
                category=sub.category,
                min_severity=sub.min_severity,
                channel=sub.channel,
                is_active=sub.is_active,
                created_at=sub.created_at,
            )
        )
    return out


async def create_subscription(
    db: AsyncSession, payload: AlertSubscriptionCreate, user_id: str | None = None
) -> AlertSubscriptionOut:
    loc = await db.scalar(select(Location).where(Location.id == payload.location_id))
    if loc is None:
        raise ValueError("Location not found.")

    existing = await db.scalar(
        select(AlertSubscription).where(
            and_(
                AlertSubscription.location_id == payload.location_id,
                AlertSubscription.category == payload.category,
                AlertSubscription.user_id == user_id,
                AlertSubscription.is_active.is_(True),
            )
        )
    )
    if existing is not None:
        existing.min_severity = payload.min_severity
        existing.channel = payload.channel
        await db.commit()
        await db.refresh(existing)
        sub = existing
    else:
        sub = AlertSubscription(
            user_id=user_id,
            location_id=payload.location_id,
            category=payload.category,
            min_severity=payload.min_severity,
            channel=payload.channel,
            is_active=True,
        )
        db.add(sub)
        await db.commit()
        await db.refresh(sub)

    return AlertSubscriptionOut(
        id=sub.id,
        location_id=sub.location_id,
        location_name=loc.name,
        category=sub.category,
        min_severity=sub.min_severity,
        channel=sub.channel,
        is_active=sub.is_active,
        created_at=sub.created_at,
    )


async def delete_subscription(db: AsyncSession, sub_id: str) -> bool:
    sub = await db.scalar(select(AlertSubscription).where(AlertSubscription.id == sub_id))
    if sub is None:
        return False
    await db.delete(sub)
    await db.commit()
    return True
