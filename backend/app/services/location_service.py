from __future__ import annotations

from typing import List

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location, UserSavedLocation
from app.providers.open_meteo import OpenMeteoClient
from app.schemas.location import LocationCreate, LocationOut, LocationSearchItem

DEFAULT_LOCATIONS = [
    {
        "name": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "timezone": "Asia/Kolkata",
        "is_default": True,
    },
    {
        "name": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "timezone": "Asia/Kolkata",
        "is_default": False,
    },
    {
        "name": "New Delhi",
        "state": "Delhi",
        "country": "India",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone": "Asia/Kolkata",
        "is_default": False,
    },
    {
        "name": "Bengaluru",
        "state": "Karnataka",
        "country": "India",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "timezone": "Asia/Kolkata",
        "is_default": False,
    },
    {
        "name": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "timezone": "Asia/Kolkata",
        "is_default": False,
    },
    {
        "name": "London",
        "state": "England",
        "country": "United Kingdom",
        "latitude": 51.5074,
        "longitude": -0.1278,
        "timezone": "Europe/London",
        "is_default": False,
    },
]


def to_location_out(loc: Location, is_default: bool = False) -> LocationOut:
    return LocationOut(
        id=loc.id,
        name=loc.name,
        state=loc.state,
        country=loc.country,
        latitude=loc.latitude,
        longitude=loc.longitude,
        timezone=loc.timezone,
        is_default=is_default,
        created_at=loc.created_at,
    )


async def ensure_default_locations(db: AsyncSession) -> List[Location]:
    existing = (await db.scalars(select(Location))).all()
    if existing:
        return list(existing)

    created: List[Location] = []
    for item in DEFAULT_LOCATIONS:
        loc = Location(
            name=str(item["name"]),
            state=str(item["state"]),
            country=str(item["country"]),
            latitude=float(item["latitude"]),
            longitude=float(item["longitude"]),
            timezone=str(item["timezone"]),
        )
        db.add(loc)
        created.append(loc)
    await db.commit()
    for loc in created:
        await db.refresh(loc)
    return created


async def find_or_create_location(
    db: AsyncSession,
    *,
    name: str,
    country: str = "",
    state: str = "",
    latitude: float,
    longitude: float,
    timezone: str = "auto",
) -> Location:
    lat_r = round(latitude, 4)
    lon_r = round(longitude, 4)
    existing = await db.scalar(
        select(Location).where(
            and_(
                Location.latitude >= lat_r - 0.02,
                Location.latitude <= lat_r + 0.02,
                Location.longitude >= lon_r - 0.02,
                Location.longitude <= lon_r + 0.02,
            )
        )
    )
    if existing is not None:
        return existing

    loc = Location(
        name=name.strip(),
        state=state.strip(),
        country=country.strip(),
        latitude=lat_r,
        longitude=lon_r,
        timezone=timezone if timezone != "auto" else "UTC",
    )
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return loc


async def resolve_location(
    db: AsyncSession,
    *,
    location_id: str | None = None,
    name: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    country: str = "",
) -> Location:
    await ensure_default_locations(db)

    if location_id:
        found = await db.scalar(select(Location).where(Location.id == location_id))
        if found is not None:
            return found

    if latitude is not None and longitude is not None:
        return await find_or_create_location(
            db,
            name=name or "Selected point",
            country=country,
            latitude=latitude,
            longitude=longitude,
        )

    if name:
        clean = name.strip()
        local = await db.scalar(
            select(Location).where(Location.name.ilike(f"%{clean}%")).limit(1)
        )
        if local is not None:
            return local

        client = OpenMeteoClient()
        try:
            matches = await client.geocode(clean, count=1, db=db)
            if matches:
                top = matches[0]
                return await find_or_create_location(
                    db,
                    name=str(top.get("name", clean)),
                    state=str(top.get("admin1", "")),
                    country=str(top.get("country", "")),
                    latitude=float(top["latitude"]),
                    longitude=float(top["longitude"]),
                    timezone=str(top.get("timezone", "UTC")),
                )
        except Exception:
            pass

    default_loc = await db.scalar(select(Location).where(Location.name == "Pune"))
    if default_loc is not None:
        return default_loc
    first = await db.scalar(select(Location).limit(1))
    assert first is not None
    return first


async def search_locations(db: AsyncSession, query: str) -> List[LocationSearchItem]:
    await ensure_default_locations(db)
    client = OpenMeteoClient()
    try:
        raw_results = await client.geocode(query.strip(), count=6, db=db)
        return [
            LocationSearchItem(
                name=str(r.get("name", "")),
                state=str(r.get("admin1", "")),
                country=str(r.get("country", "")),
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
                timezone=str(r.get("timezone", "UTC")),
            )
            for r in raw_results
        ]
    except Exception:
        local = (
            await db.scalars(
                select(Location).where(Location.name.ilike(f"%{query.strip()}%")).limit(6)
            )
        ).all()
        return [
            LocationSearchItem(
                name=loc.name,
                state=loc.state,
                country=loc.country,
                latitude=loc.latitude,
                longitude=loc.longitude,
                timezone=loc.timezone,
            )
            for loc in local
        ]


async def list_saved_locations(
    db: AsyncSession, user_id: str | None = None
) -> List[LocationOut]:
    defaults = await ensure_default_locations(db)
    if user_id:
        rows = (
            await db.scalars(
                select(UserSavedLocation).where(UserSavedLocation.user_id == user_id)
            )
        ).all()
        if rows:
            out: List[LocationOut] = []
            for row in rows:
                loc = await db.scalar(select(Location).where(Location.id == row.location_id))
                if loc is not None:
                    out.append(to_location_out(loc, is_default=row.is_default))
            if out:
                return out
    return [to_location_out(loc, is_default=(loc.name == "Pune")) for loc in defaults]


async def save_location_for_user(
    db: AsyncSession, payload: LocationCreate, user_id: str | None = None
) -> LocationOut:
    loc = await find_or_create_location(
        db,
        name=payload.name,
        state=payload.state,
        country=payload.country,
        latitude=payload.latitude,
        longitude=payload.longitude,
        timezone=payload.timezone,
    )
    if user_id:
        existing = await db.scalar(
            select(UserSavedLocation).where(
                and_(
                    UserSavedLocation.user_id == user_id,
                    UserSavedLocation.location_id == loc.id,
                )
            )
        )
        if existing is None:
            db.add(
                UserSavedLocation(
                    user_id=user_id,
                    location_id=loc.id,
                    is_default=payload.is_default,
                )
            )
            await db.commit()
    return to_location_out(loc, is_default=payload.is_default)


async def delete_saved_location(
    db: AsyncSession, location_id: str, user_id: str | None = None
) -> bool:
    if user_id:
        link = await db.scalar(
            select(UserSavedLocation).where(
                and_(
                    UserSavedLocation.user_id == user_id,
                    UserSavedLocation.location_id == location_id,
                )
            )
        )
        if link is not None:
            await db.delete(link)
            await db.commit()
            return True
    loc = await db.scalar(select(Location).where(Location.id == location_id))
    if loc is None or loc.name == "Pune":
        return False
    await db.delete(loc)
    await db.commit()
    return True
