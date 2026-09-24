"""
Authentication service for user registration, login, and token management.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models.user import User
from ..schemas.auth import TokenData, UserCreate, UserLogin

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


class AuthService:
    """Service for authentication and authorization."""

    def __init__(self, db: Session):
        self.db = db

    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            raise ValueError("Password exceeds bcrypt's 72-byte limit")
        return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against a hash."""
        password_bytes = plain_password.encode("utf-8")
        if len(password_bytes) > 72:
            return False
        try:
            return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
        except ValueError:
            # Malformed stored hash
            return False

    def create_access_token(
        self,
        data: dict,
        expires_delta: Optional[timedelta] = None,
        token_type: str = "access",
    ) -> str:
        """Create a JWT access token."""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(
                minutes=settings.jwt_access_token_expire_minutes
            )
        to_encode.update({"exp": expire, "type": token_type})
        encoded_jwt = jwt.encode(
            to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )
        return encoded_jwt

    def create_refresh_token(self, data: dict) -> str:
        """Create a JWT refresh token."""
        expires_delta = timedelta(days=settings.jwt_refresh_token_expire_days)
        return self.create_access_token(data, expires_delta, token_type="refresh")

    def decode_token(self, token: str, expected_type: str = "access") -> Optional[TokenData]:
        """Decode and validate a JWT token."""
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            user_id: str = payload.get("sub")
            version = payload.get("v", 0)
            if (
                user_id is None
                or payload.get("type") != expected_type
                or not isinstance(version, int)
                or version < 0
            ):
                return None
            return TokenData(user_id=user_id, version=version)
        except InvalidTokenError:
            return None

    def get_current_user(self, token: str = Depends(oauth2_scheme)) -> Optional[User]:
        """Get the current user from JWT token."""
        if token is None:
            return None

        token_data = self.decode_token(token)
        if token_data is None:
            return None

        user = self.db.query(User).filter(User.uuid == token_data.user_id).first()
        return user if user and user.is_active and user.auth_version == token_data.version else None

    def get_current_user_required(self, token: str = Depends(oauth2_scheme)) -> User:
        """Get the current user or raise 401 if not authenticated."""
        if token is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token_data = self.decode_token(token)
        if token_data is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = self.db.query(User).filter(User.uuid == token_data.user_id).first()
        if user is None or user.auth_version != token_data.version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Inactive user",
            )

        return user

    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate a user with email and password."""
        user = self.db.query(User).filter(func.lower(User.email) == email.lower()).first()
        if not user:
            return None
        if not user.hashed_password:
            return None
        if not self.verify_password(password, user.hashed_password):
            return None
        return user

    def create_user(self, user_data: UserCreate) -> User:
        """Create a new user."""
        # Check if user already exists
        email = str(user_data.email).lower()
        existing_user = self.db.query(User).filter(func.lower(User.email) == email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Create user
        user = User(
            email=email,
            full_name=user_data.full_name,
            hashed_password=self.hash_password(user_data.password),
            is_active=True,
            is_verified=False,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def register_user(self, user_data: UserCreate) -> dict:
        """Create a new user and return auth tokens."""
        user = self.create_user(user_data)
        user.last_login_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(user)

        access_token = self.create_access_token(data={"sub": user.uuid, "v": user.auth_version})
        refresh_token = self.create_refresh_token(data={"sub": user.uuid, "v": user.auth_version})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user,
        }

    def create_user_with_google(self, google_data: dict) -> User:
        """Create or update a user with Google OAuth data."""
        email = google_data["email"].lower()
        # Check if user exists with this Google ID
        user = self.db.query(User).filter(User.google_id == google_data["id"]).first()

        if user:
            if not user.is_active:
                raise HTTPException(status_code=403, detail="Inactive user")
            user.last_login_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(user)
            return user

        # Check if user exists with this email
        user = self.db.query(User).filter(func.lower(User.email) == email).first()

        if user:
            if not user.is_active:
                raise HTTPException(status_code=403, detail="Inactive user")
            if user.google_id or not google_data.get("authoritative_email"):
                raise HTTPException(
                    status_code=409,
                    detail="Sign in with your password or reset it to access this account.",
                )
            user.google_id = google_data["id"]
            user.is_verified = True
            user.last_login_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(user)
            return user

        # Create new user
        user = User(
            email=email,
            full_name=google_data.get("name"),
            google_id=google_data["id"],
            is_active=True,
            is_verified=True,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def login_user(self, login_data: UserLogin) -> dict:
        """Login a user and return tokens."""
        user = self.authenticate_user(login_data.email, login_data.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user",
            )

        # Update last login
        user.last_login_at = datetime.now(timezone.utc)
        self.db.commit()

        # Generate tokens
        access_token = self.create_access_token(data={"sub": user.uuid, "v": user.auth_version})
        refresh_token = self.create_refresh_token(data={"sub": user.uuid, "v": user.auth_version})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user,
        }

    def prepare_password_reset(self, email: str) -> Optional[str]:
        """Return a short-lived reset token, throttling sends per account."""
        user = (
            self.db.query(User)
            .filter(func.lower(User.email) == email.lower())
            .with_for_update()
            .first()
        )
        if not user or not user.is_active:
            return None

        now = datetime.now(timezone.utc)
        last_sent = user.password_reset_sent_at
        if last_sent and now - last_sent.replace(tzinfo=timezone.utc) < timedelta(minutes=1):
            return None

        user.password_reset_sent_at = now
        self.db.commit()
        return self.create_access_token(
            data={"sub": user.uuid, "v": user.auth_version},
            expires_delta=timedelta(minutes=30),
            token_type="password_reset",
        )

    def reset_password(self, token: str, new_password: str) -> None:
        """Consume a reset link once and revoke previously issued sessions."""
        token_data = self.decode_token(token, expected_type="password_reset")
        if token_data is None:
            raise HTTPException(status_code=400, detail="Invalid or expired reset link")
        user = self.db.query(User).filter(User.uuid == token_data.user_id).with_for_update().first()
        if not user or not user.is_active or user.auth_version != token_data.version:
            raise HTTPException(status_code=400, detail="Invalid or expired reset link")
        user.hashed_password = self.hash_password(new_password)
        user.auth_version += 1
        user.is_verified = True
        self.db.commit()


def get_auth_service(db=Depends(get_db)) -> AuthService:
    """Dependency for getting AuthService."""
    return AuthService(db)


# Reusable dependencies for routes
def get_optional_current_user(
    token: str = Depends(oauth2_scheme),
    db=Depends(get_db),
) -> Optional[User]:
    """Dependency to get current user or None (for public endpoints)."""
    if token is None:
        return None
    token_data = AuthService(db).decode_token(token)
    if token_data is None:
        return None
    user = db.query(User).filter(User.uuid == token_data.user_id).first()
    return user if user and user.is_active and user.auth_version == token_data.version else None


def get_current_user_required(
    token: str = Depends(oauth2_scheme),
    db=Depends(get_db),
) -> User:
    """Dependency to get current user or raise 401."""
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_data = AuthService(db).decode_token(token)
    if token_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.uuid == token_data.user_id).first()
    if user is None or user.auth_version != token_data.version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    return user
