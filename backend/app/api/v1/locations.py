from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.database import get_db
from app.models.user import User
from app.schemas.location import LocationCreate, LocationOut, LocationSearchItem
from app.services.location_service import (
    delete_saved_location,
    list_saved_locations,
    save_location_for_user,
    search_locations,
)

router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get("/search", response_model=List[LocationSearchItem])
async def search(
    q: str = Query(..., min_length=2, max_length=100),
    db: AsyncSession = Depends(get_db),
) -> List[LocationSearchItem]:
    return await search_locations(db, q)


@router.get("/saved", response_model=List[LocationOut])
async def saved(
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> List[LocationOut]:
    return await list_saved_locations(db, user_id=user.id if user else None)


@router.post("", response_model=LocationOut, status_code=status.HTTP_201_CREATED)
async def save(
    payload: LocationCreate,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> LocationOut:
    return await save_location_for_user(db, payload, user_id=user.id if user else None)


@router.delete("/{location_id}")
async def remove(
    location_id: str,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    ok = await delete_saved_location(db, location_id, user_id=user.id if user else None)
    if not ok:
        raise HTTPException(status_code=404, detail="Location not found or cannot be removed.")
    return {"deleted": True, "location_id": location_id}
