"""
Authentication routes for user registration, login, OAuth, and token management.

Endpoints:
- POST /auth/register - Register a new user
- POST /auth/login - Login with email/password
- POST /auth/google - Login/register with Google OAuth
- POST /auth/password-reset/request - Email a password reset link
- POST /auth/password-reset/confirm - Set a new password with that link
- POST /auth/refresh - Refresh access token
- GET /auth/me - Get current user profile
- PUT /auth/me - Update current user profile
- POST /auth/change-password - Change password
- POST /auth/logout - Invalidate token
"""

import logging
import time
from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from typing import Optional
from urllib.parse import quote

import httpx
from fastapi import (
    APIRouter,
    Body,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)

from ..config import settings
from ..database import get_db
from ..models.user import User
from ..schemas.auth import (
    ChangePassword,
    PasswordResetConfirm,
    PasswordResetRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from ..services.auth import (
    AuthService,
    get_auth_service,
    get_current_user_required,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)

_auth_attempts: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
_auth_attempts_lock = Lock()


def limit_auth_requests(request: Request) -> None:
    """Bound credential and email endpoint attempts per client and route."""
    client_ip = request.client.host if request.client else "unknown"
    if settings.is_production:
        client_ip = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip() or client_ip
    key = (client_ip, request.url.path)
    now = time.monotonic()
    limit = min(settings.rate_limit_per_minute, 20)
    with _auth_attempts_lock:
        attempts = _auth_attempts.setdefault(key, deque())
        _auth_attempts.move_to_end(key)
        while attempts and now - attempts[0] >= 60:
            attempts.popleft()
        if len(attempts) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again shortly.",
                headers={"Retry-After": str(ceil(60 - (now - attempts[0])))},
            )
        attempts.append(now)
        # ponytail: O(1) per request and bounded memory (10k clients x 20 hits).
        # Process-local for Render's single worker; use Redis if replicas are added.
        if len(_auth_attempts) > 10000:
            _auth_attempts.popitem(last=False)


def _set_refresh_cookie(response: Response, token: str) -> None:
    """Store refresh credentials outside JavaScript-accessible browser storage."""
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=True,
        secure=settings.is_production,
        samesite="none" if settings.is_production else "lax",
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        path=f"{settings.api_v1_prefix}/auth",
    )


@router.post(
    "/register",
    dependencies=[Depends(limit_auth_requests)],
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    user_data: UserCreate,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Register a new user with email and password.

    - **email**: User's email address (must be unique)
    - **password**: Strong password (min 8 characters)
    - **full_name**: Optional display name

    Returns JWT access and refresh tokens.
    """
    result = auth_service.register_user(user_data)
    _set_refresh_cookie(response, result["refresh_token"])
    return result


@router.post(
    "/login",
    dependencies=[Depends(limit_auth_requests)],
    response_model=TokenResponse,
    summary="Login with email and password",
)
def login(
    login_data: UserLogin,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Authenticate a user and return JWT tokens.

    - **email**: User's email
    - **password**: User's password

    Returns access token (short-lived) and refresh token (long-lived).
    """
    result = auth_service.login_user(login_data)
    _set_refresh_cookie(response, result["refresh_token"])
    return result


@router.post(
    "/google",
    dependencies=[Depends(limit_auth_requests)],
    response_model=TokenResponse,
    summary="Login or register with Google OAuth",
)
def google_auth(
    response: Response,
    token: str = Body(..., embed=True, description="Google ID token from Google Identity Services"),
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Authenticate with Google OAuth.

    Send the Google ID token as JSON: {"token": "<id_token>"}.
    The system will create a new account or link to an existing one.
    """
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not configured.",
        )

    # Verify Google token and get user info
    try:
        from google.auth.transport import requests
        from google.oauth2 import id_token

        # Verify signature (and audience, when a client ID is configured)
        id_info = id_token.verify_oauth2_token(
            token,
            requests.Request(),
            audience=settings.google_client_id,
        )
        if not id_info.get("sub") or not id_info.get("email") or not id_info.get("email_verified"):
            raise ValueError("Google account does not provide a verified email")

        google_data = {
            "id": id_info.get("sub"),
            "email": id_info.get("email"),
            "name": id_info.get("name"),
            "picture": id_info.get("picture"),
            "authoritative_email": id_info["email"].lower().endswith("@gmail.com")
            or bool(id_info.get("hd")),
        }
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token.",
        )

    # Create or update user
    user = auth_service.create_user_with_google(google_data)

    # Generate tokens
    access_token = auth_service.create_access_token(data={"sub": user.uuid, "v": user.auth_version})
    refresh_token = auth_service.create_refresh_token(
        data={"sub": user.uuid, "v": user.auth_version}
    )

    result = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
    }
    _set_refresh_cookie(response, refresh_token)
    return result


@router.post(
    "/password-reset/request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_auth_requests)],
)
def request_password_reset(
    data: PasswordResetRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Send a short-lived link without revealing whether the address has an account."""
    if (
        not settings.resend_api_key
        or not settings.email_from
        or (settings.is_production and not settings.frontend_url.startswith("https://"))
    ):
        raise HTTPException(status_code=503, detail="Password reset email is not configured.")

    token = auth_service.prepare_password_reset(str(data.email))
    if token:
        link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={quote(token, safe='')}"
        try:
            response = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={
                    "from": settings.email_from,
                    "to": [str(data.email)],
                    "subject": "Reset your Ilm AI password",
                    "text": (
                        f"Use this link to set a new Ilm AI password:\n\n{link}\n\n"
                        "This link expires in 30 minutes. If you did not request it, ignore this email."
                    ),
                },
                timeout=10.0,
            )
            response.raise_for_status()
        except httpx.HTTPError:
            logger.exception("Password reset email delivery failed")

    return {"message": "If an account exists for this email, a reset link has been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(
    data: PasswordResetConfirm,
    auth_service: AuthService = Depends(get_auth_service),
):
    auth_service.reset_password(data.token, data.new_password)
    return {"message": "Password updated. Sign in with your new password."}


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
def refresh_token(
    response: Response,
    req: Optional[dict] = Body(default=None),
    refresh_cookie: Optional[str] = Cookie(default=None, alias="refresh_token"),
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Get a new access token using a refresh token.

    - **refresh_token**: Valid refresh token

    Returns a new access/refresh token pair.
    """
    refresh_token = (req or {}).get("refresh_token") or refresh_cookie
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="refresh_token is required",
        )
    token_data = auth_service.decode_token(refresh_token, expected_type="refresh")
    if token_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = auth_service.db.query(User).filter(User.uuid == token_data.user_id).first()
    if not user or not user.is_active or user.auth_version != token_data.version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    new_access = auth_service.create_access_token(data={"sub": user.uuid, "v": user.auth_version})
    new_refresh = auth_service.create_refresh_token(data={"sub": user.uuid, "v": user.auth_version})

    result = {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "user": user,
    }
    _set_refresh_cookie(response, new_refresh)
    return result


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
def get_me(
    current_user: User = Depends(get_current_user_required),
):
    """
    Get the currently authenticated user's profile.

    Requires a valid JWT token in the Authorization header.
    """
    return current_user


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile",
)
def update_me(
    full_name: Optional[str] = None,
    preferred_language: Optional[str] = None,
    avatar_url: Optional[str] = None,
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """
    Update the current user's profile.

    - **full_name**: New display name
    - **preferred_language**: Language preference (en, uz, ru)
    - **avatar_url**: Profile picture URL
    """
    if full_name is not None:
        current_user.full_name = full_name
    if preferred_language is not None:
        if preferred_language not in ("en", "uz", "ru"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid language. Must be one of: en, uz, ru",
            )
        current_user.preferred_language = preferred_language
    if avatar_url is not None:
        current_user.avatar_url = avatar_url

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    summary="Change account password",
)
def change_password(
    passwords: ChangePassword,
    current_user: User = Depends(get_current_user_required),
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Change the current user's password.

    - **current_password**: Current password for verification
    - **new_password**: New password (min 8 characters)
    """
    if not current_user.hashed_password or not auth_service.verify_password(
        passwords.current_password, current_user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    current_user.hashed_password = auth_service.hash_password(passwords.new_password)
    current_user.auth_version += 1
    auth_service.db.commit()

    return {"message": "Password changed successfully"}


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="Logout (invalidate token)",
)
def logout(
    response: Response,
    current_user: User = Depends(get_current_user_required),
):
    """
    Logout the current user.

    In a JWT-based system, token invalidation is handled client-side
    by discarding the tokens. Future improvements could include
    a token blacklist in Redis.
    """
    response.delete_cookie(key="refresh_token", path="/api/v1/auth")
    return {"message": "Logged out successfully."}
