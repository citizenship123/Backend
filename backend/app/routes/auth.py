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

import base64
import logging
import re
from email.message import EmailMessage
from email.utils import formataddr, getaddresses
from typing import Optional
from urllib.parse import quote

import httpx
from email_validator import EmailNotValidError, validate_email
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
from google.auth import exceptions as google_auth_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models.user import User
from ..schemas.auth import (
    ChangePassword,
    MobileRefreshRequest,
    MobileTokenResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    ProfileUpdate,
    RefreshRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from ..services.auth import (
    AuthService,
    get_auth_service,
    get_current_user_required,
    get_optional_current_user,
)
from ..services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)

AUTH_ATTEMPTS_PER_MINUTE = 20
_LOCAL_DEVELOPMENT_ORIGIN = re.compile(r"https?://(localhost|127\.0\.0\.1)(:\d+)?")

_auth_attempts = SlidingWindowLimiter()


def limit_auth_requests(request: Request) -> None:
    """Bound credential and email endpoint attempts per client and route."""
    # The ASGI server must normalize trusted proxy headers. Never trust a
    # forwarding header supplied directly by the caller.
    client_ip = request.client.host if request.client else "unknown"
    _auth_attempts.check(
        (client_ip, request.url.path),
        min(settings.rate_limit_per_minute, AUTH_ATTEMPTS_PER_MINUTE),
    )


def reject_cross_site_origin(request: Request) -> None:
    """Refuse cookie-authenticated calls made by a page on another site.

    The refresh cookie is SameSite=None in production, so browsers attach it to
    cross-site form posts that CORS does not preflight. Browsers always send
    Origin on those, which lets this check tell them apart from the app itself;
    native clients send no Origin and are unaffected.
    """
    origin = request.headers.get("origin")
    if origin is None:
        return
    trusted_origins = {settings.frontend_url.rstrip("/"), *settings.cors_origins_list}
    if origin.rstrip("/") in trusted_origins:
        return
    if settings.is_development and _LOCAL_DEVELOPMENT_ORIGIN.fullmatch(origin):
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin is not allowed")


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


def _email_sender() -> Optional[dict[str, str]]:
    """Validate the configured sender before creating a reset token."""
    if not settings.email_from or any(char in settings.email_from for char in "\r\n"):
        return None
    addresses = getaddresses([settings.email_from])
    if len(addresses) != 1:
        return None
    try:
        email = validate_email(addresses[0][1], check_deliverability=False).normalized
    except EmailNotValidError:
        return None
    sender = {"email": email}
    if addresses[0][0]:
        sender["name"] = addresses[0][0]
    return sender


def _reset_email_text(link: str) -> str:
    return (
        f"Use this link to set a new Ilm AI password:\n\n{link}\n\n"
        "This link expires in 30 minutes. "
        "If you did not request it, ignore this email."
    )


def _send_brevo_email(recipient: str, link: str, sender: dict[str, str], api_key: str) -> None:
    response = httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": api_key, "Content-Type": "application/json"},
        json={
            "sender": sender,
            "to": [{"email": recipient}],
            "subject": "Reset your Ilm AI password",
            "textContent": _reset_email_text(link),
        },
        timeout=10.0,
    )
    response.raise_for_status()


def _send_gmail_email(recipient: str, link: str, sender: dict[str, str]) -> None:
    client_id = settings.gmail_oauth_client_id
    client_secret = settings.gmail_oauth_client_secret
    refresh_token = settings.gmail_oauth_refresh_token
    if not client_id or not client_secret or not refresh_token:
        raise ValueError("Gmail OAuth credentials are incomplete")

    token_response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=10.0,
    )
    token_response.raise_for_status()
    token_data = token_response.json()
    access_token = token_data.get("access_token") if isinstance(token_data, dict) else None
    if not isinstance(access_token, str) or not access_token:
        raise ValueError("Gmail OAuth response did not contain an access token")

    message = EmailMessage()
    message["From"] = formataddr((sender.get("name", ""), sender["email"]))
    message["To"] = recipient
    message["Subject"] = "Reset your Ilm AI password"
    message.set_content(_reset_email_text(link))
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    response = httpx.post(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"raw": raw},
        timeout=10.0,
    )
    response.raise_for_status()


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


def _reject_browser_origin(request: Request) -> None:
    # Browser-origin guard only; absence of Origin does not attest a native app.
    # Refresh tokens remain bearer credentials protected by rotation and revocation.
    if request.headers.get("origin"):
        raise HTTPException(status_code=403, detail="Browser origin is not allowed")


@router.post(
    "/mobile/register",
    dependencies=[Depends(limit_auth_requests), Depends(_reject_browser_origin)],
    response_model=MobileTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def mobile_register(
    user_data: UserCreate,
    auth_service: AuthService = Depends(get_auth_service),
):
    return auth_service.register_user(user_data)


@router.post(
    "/mobile/login",
    dependencies=[Depends(limit_auth_requests), Depends(_reject_browser_origin)],
    response_model=MobileTokenResponse,
)
def mobile_login(
    login_data: UserLogin,
    auth_service: AuthService = Depends(get_auth_service),
):
    return auth_service.login_user(login_data)


@router.post(
    "/mobile/refresh",
    dependencies=[Depends(limit_auth_requests), Depends(_reject_browser_origin)],
    response_model=MobileTokenResponse,
)
def mobile_refresh(
    data: MobileRefreshRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    return refresh_token(
        response,
        RefreshRequest(refresh_token=data.refresh_token),
        None,
        auth_service,
    )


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

    invalid_token = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid Google token.",
    )
    try:
        # Verifies the signature, expiry, issuer and audience.
        id_info = google_id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            audience=settings.google_client_id,
        )
    except google_auth_exceptions.TransportError as exc:
        # Google's signing keys could not be fetched: an outage, not a bad token.
        logger.exception("Google signing keys are unreachable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is temporarily unavailable.",
        ) from exc
    except (ValueError, google_auth_exceptions.GoogleAuthError) as exc:
        raise invalid_token from exc

    email = id_info.get("email")
    if not id_info.get("sub") or not isinstance(email, str) or not id_info.get("email_verified"):
        raise invalid_token

    google_data = {
        "id": id_info["sub"],
        "email": email,
        "name": id_info.get("name"),
        "picture": id_info.get("picture"),
        "authoritative_email": email.lower().endswith("@gmail.com") or bool(id_info.get("hd")),
    }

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
    sender = _email_sender()
    gmail_ready = (
        settings.gmail_sender_email
        and settings.gmail_oauth_client_id
        and settings.gmail_oauth_client_secret
        and settings.gmail_oauth_refresh_token
        and sender
        and sender["email"].casefold() == str(settings.gmail_sender_email).casefold()
    )
    provider_ready = (
        bool(settings.brevo_api_key) if settings.email_provider == "brevo" else bool(gmail_ready)
    )
    if (
        not provider_ready
        or sender is None
        or (settings.is_production and not settings.frontend_url.startswith("https://"))
    ):
        raise HTTPException(status_code=503, detail="Password reset email is not configured.")

    token = auth_service.prepare_password_reset(str(data.email))
    if token:
        link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={quote(token, safe='')}"
        try:
            if settings.email_provider == "gmail":
                _send_gmail_email(str(data.email), link, sender)
            else:
                api_key = settings.brevo_api_key
                if not api_key:
                    raise ValueError("Brevo API key is unavailable")
                _send_brevo_email(str(data.email), link, sender, api_key)
        except (httpx.HTTPError, ValueError) as exc:
            logger.error("Password reset email delivery failed: %s", type(exc).__name__)
            auth_service.clear_password_reset_throttle(str(data.email))

    return {"message": "If an account exists for this email, a reset link has been sent."}


@router.post("/password-reset/confirm", dependencies=[Depends(limit_auth_requests)])
def confirm_password_reset(
    data: PasswordResetConfirm,
    auth_service: AuthService = Depends(get_auth_service),
):
    auth_service.reset_password(data.token, data.new_password)
    return {"message": "Password updated. Sign in with your new password."}


@router.post(
    "/refresh",
    dependencies=[Depends(limit_auth_requests), Depends(reject_cross_site_origin)],
    response_model=TokenResponse,
    summary="Refresh access token",
)
def refresh_token(
    response: Response,
    req: Optional[RefreshRequest] = Body(default=None),
    refresh_cookie: Optional[str] = Cookie(default=None, alias="refresh_token"),
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Get a new access token using a refresh token.

    - **refresh_token**: Valid refresh token

    Returns a new access/refresh token pair.
    """
    refresh_token = (req.refresh_token if req else None) or refresh_cookie
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="refresh_token is required",
        )
    user, new_access, new_refresh = auth_service.rotate_refresh_token(refresh_token)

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
    profile: ProfileUpdate,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """
    Update the current user's profile. Fields left out are not changed.

    - **full_name**: New display name
    - **preferred_language**: Language preference (en, uz, ru)
    - **avatar_url**: Profile picture URL (http or https)
    """
    changes = profile.model_dump(exclude_unset=True)
    if changes.get("preferred_language", "") is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="preferred_language cannot be cleared",
        )
    if "avatar_url" in changes and changes["avatar_url"] is not None:
        changes["avatar_url"] = str(changes["avatar_url"])
    for field_name, value in changes.items():
        setattr(current_user, field_name, value)

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post(
    "/change-password",
    dependencies=[Depends(limit_auth_requests)],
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
    dependencies=[Depends(reject_cross_site_origin)],
    status_code=status.HTTP_200_OK,
    summary="Logout (invalidate token)",
)
def logout(
    response: Response,
    req: Optional[RefreshRequest] = Body(default=None),
    refresh_cookie: Optional[str] = Cookie(default=None, alias="refresh_token"),
    current_user: Optional[User] = Depends(get_optional_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    """
    Logout the current user.

    Revokes all sessions, including access tokens already issued on other devices.
    """
    user = current_user
    if user is None:
        token = (req.refresh_token if req else None) or refresh_cookie
        user = auth_service.get_user_for_refresh_token(token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    auth_service.revoke_all_sessions(user)
    response.delete_cookie(key="refresh_token", path=f"{settings.api_v1_prefix}/auth")
    return {"message": "Logged out successfully."}
