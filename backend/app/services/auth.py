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
        # bcrypt only reads the first 72 bytes of a password.
        password_bytes = password.encode("utf-8")[:72]
        return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against a hash."""
        password_bytes = plain_password.encode("utf-8")[:72]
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
            if user_id is None or payload.get("type") != expected_type:
                return None
            return TokenData(user_id=user_id)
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
        return user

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
        if user is None:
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
        user = self.db.query(User).filter(User.email == email).first()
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
        existing_user = self.db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Create user
        user = User(
            email=user_data.email,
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

        access_token = self.create_access_token(data={"sub": user.uuid})
        refresh_token = self.create_refresh_token(data={"sub": user.uuid})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user,
        }

    def create_user_with_google(self, google_data: dict) -> User:
        """Create or update a user with Google OAuth data."""
        # Check if user exists with this Google ID
        user = self.db.query(User).filter(User.google_id == google_data["id"]).first()

        if user:
            # Update existing user
            user.google_access_token = google_data.get("access_token")
            user.last_login_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(user)
            return user

        # Check if user exists with this email
        user = self.db.query(User).filter(User.email == google_data["email"]).first()

        if user:
            # Link Google account
            user.google_id = google_data["id"]
            user.google_access_token = google_data.get("access_token")
            user.is_verified = True
            user.last_login_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(user)
            return user

        # Create new user
        user = User(
            email=google_data["email"],
            full_name=google_data.get("name"),
            google_id=google_data["id"],
            google_access_token=google_data.get("access_token"),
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
        access_token = self.create_access_token(data={"sub": user.uuid})
        refresh_token = self.create_refresh_token(data={"sub": user.uuid})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user,
        }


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
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id: str = payload.get("sub")
        if user_id is None or payload.get("type") != "access":
            return None
        user = db.query(User).filter(User.uuid == user_id).first()
        return user
    except InvalidTokenError:
        return None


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

    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id: str = payload.get("sub")
        if user_id is None or payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.uuid == user_id).first()
    if user is None:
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
