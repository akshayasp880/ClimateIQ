from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User, UserPreference
from app.schemas.auth import (
    LoginRequest,
    PreferenceOut,
    PreferenceUpdate,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def _to_user_out(user: User) -> UserOut:
    pref = user.preferences
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        preferences=PreferenceOut(
            preferred_unit=pref.preferred_unit if pref else "celsius",  # type: ignore[arg-type]
            preferred_language=pref.preferred_language if pref else "en",  # type: ignore[arg-type]
            theme=pref.theme if pref else "dark",  # type: ignore[arg-type]
            notification_enabled=pref.notification_enabled if pref else True,
        ),
    )


async def register_user(db: AsyncSession, payload: RegisterRequest) -> tuple[UserOut, TokenResponse]:
    existing = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise ValueError("An account with this email already exists.")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await db.flush()

    pref = UserPreference(user_id=user.id)
    db.add(pref)
    await db.commit()

    loaded = await db.scalar(
        select(User).options(selectinload(User.preferences)).where(User.id == user.id)
    )
    assert loaded is not None
    tokens = TokenResponse(
        access_token=create_access_token(loaded.id, {"email": loaded.email}),
        refresh_token=create_refresh_token(loaded.id),
    )
    return _to_user_out(loaded), tokens


async def login_user(db: AsyncSession, payload: LoginRequest) -> tuple[UserOut, TokenResponse]:
    user = await db.scalar(
        select(User)
        .options(selectinload(User.preferences))
        .where(User.email == payload.email.lower().strip())
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise ValueError("Invalid email or password.")
    if not user.is_active:
        raise ValueError("This account is inactive.")

    tokens = TokenResponse(
        access_token=create_access_token(user.id, {"email": user.email}),
        refresh_token=create_refresh_token(user.id),
    )
    return _to_user_out(user), tokens


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> TokenResponse:
    decoded = decode_token(refresh_token)
    if decoded is None or decoded.get("type") != "refresh":
        raise ValueError("Invalid refresh token.")
    user_id = decoded.get("sub")
    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise ValueError("User no longer exists or is inactive.")
    return TokenResponse(
        access_token=create_access_token(user.id, {"email": user.email}),
        refresh_token=create_refresh_token(user.id),
    )


async def get_user_out(db: AsyncSession, user: User) -> UserOut:
    loaded = await db.scalar(
        select(User).options(selectinload(User.preferences)).where(User.id == user.id)
    )
    assert loaded is not None
    return _to_user_out(loaded)


async def update_user_preferences(
    db: AsyncSession, user: User, payload: PreferenceUpdate
) -> PreferenceOut:
    pref = await db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if pref is None:
        pref = UserPreference(user_id=user.id)
        db.add(pref)

    if payload.preferred_unit is not None:
        pref.preferred_unit = payload.preferred_unit
    if payload.preferred_language is not None:
        pref.preferred_language = payload.preferred_language
    if payload.theme is not None:
        pref.theme = payload.theme
    if payload.notification_enabled is not None:
        pref.notification_enabled = payload.notification_enabled

    await db.commit()
    await db.refresh(pref)
    return PreferenceOut(
        preferred_unit=pref.preferred_unit,  # type: ignore[arg-type]
        preferred_language=pref.preferred_language,  # type: ignore[arg-type]
        theme=pref.theme,  # type: ignore[arg-type]
        notification_enabled=pref.notification_enabled,
    )
