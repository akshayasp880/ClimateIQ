from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class PreferenceOut(BaseModel):
    preferred_unit: Literal["celsius", "fahrenheit"] = "celsius"
    preferred_language: Literal["en", "hi", "mr"] = "en"
    theme: Literal["dark", "light"] = "dark"
    notification_enabled: bool = True


class PreferenceUpdate(BaseModel):
    preferred_unit: Literal["celsius", "fahrenheit"] | None = None
    preferred_language: Literal["en", "hi", "mr"] | None = None
    theme: Literal["dark", "light"] | None = None
    notification_enabled: bool | None = None


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    is_active: bool
    created_at: datetime
    preferences: PreferenceOut
