"""
Authentication schemas for request/response validation.
"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator


def validate_new_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return password


class UserCreate(BaseModel):
    """Schema for user registration."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)
    full_name: Optional[str] = Field(None, max_length=255)

    _check_password = field_validator("password")(validate_new_password)


class UserLogin(BaseModel):
    """Schema for user login."""

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema for user response."""

    id: int
    uuid: str
    email: EmailStr
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: bool
    is_verified: bool
    role: str
    preferred_language: str
    # False for Google-only accounts, which have no password to change.
    has_password: bool = True
    created_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ProfileUpdate(BaseModel):
    """Editable profile fields; omitted fields are left unchanged."""

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    preferred_language: Optional[Literal["en", "uz", "ru"]] = None
    avatar_url: Optional[HttpUrl] = Field(default=None, max_length=2048)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TokenData(BaseModel):
    """Schema for JWT token data."""

    user_id: str
    version: int = 0


class TokenResponse(BaseModel):
    """Schema for token response."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class MobileTokenResponse(TokenResponse):
    """Native clients store this credential in the device keychain/keystore."""

    refresh_token: str


class MobileRefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, min_length=1)


class GoogleAuthResponse(BaseModel):
    """Schema for Google OAuth response."""

    id: str
    email: EmailStr
    name: Optional[str] = None
    picture: Optional[str] = None
    access_token: Optional[str] = None


class PasswordResetRequest(BaseModel):
    """Schema for password reset request."""

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Schema for password reset confirmation."""

    token: str
    new_password: str = Field(..., min_length=8, max_length=100)

    _check_password = field_validator("new_password")(validate_new_password)


class ChangePassword(BaseModel):
    """Schema for changing password."""

    current_password: str
    new_password: str = Field(..., min_length=8, max_length=100)

    _check_password = field_validator("new_password")(validate_new_password)
