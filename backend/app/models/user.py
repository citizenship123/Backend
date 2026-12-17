"""
User models for authentication and user management.
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from .conversation import Conversation
    from .document import Document
    from .learning import KnowledgeGap, LearningGoal, LearningPlan
    from .quiz import QuizAttempt
    from .telegram import TelegramUser
    from .workspace import WorkspaceMember


class UserRole(str, Enum):
    """User role enumeration."""

    FREE = "free"
    PREMIUM = "premium"
    ADMIN = "admin"


class RefreshSession(Base):
    """Hashed refresh token; consumed atomically on rotation."""

    __tablename__ = "refresh_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_uuid: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.uuid", ondelete="CASCADE"), nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class User(Base):
    """User model for authentication and profile management."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    uuid: Mapped[str] = mapped_column(
        String(36),
        default=lambda: str(uuid.uuid4()),
        unique=True,
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Authentication
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)

    # OAuth
    google_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    google_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    auth_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    password_reset_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Profile
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")  # en, uz, ru
    timezone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Role (derived from subscription status)
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole), default=UserRole.FREE, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    documents: Mapped[list["Document"]] = relationship(
        "Document", back_populates="user", cascade="all, delete-orphan"
    )
    quiz_attempts: Mapped[list["QuizAttempt"]] = relationship(
        "QuizAttempt", back_populates="user", cascade="all, delete-orphan"
    )
    learning_plans: Mapped[list["LearningPlan"]] = relationship(
        "LearningPlan", back_populates="user", cascade="all, delete-orphan"
    )
    learning_goals: Mapped[list["LearningGoal"]] = relationship(
        "LearningGoal", back_populates="user", cascade="all, delete-orphan"
    )
    knowledge_gaps: Mapped[list["KnowledgeGap"]] = relationship(
        "KnowledgeGap", back_populates="user", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="user", cascade="all, delete-orphan"
    )
    telegram_users: Mapped[list["TelegramUser"]] = relationship(
        "TelegramUser", back_populates="user", cascade="all, delete-orphan"
    )
    workspace_memberships: Mapped[list["WorkspaceMember"]] = relationship(
        "WorkspaceMember",
        back_populates="user",
        foreign_keys="WorkspaceMember.user_id",
        cascade="all, delete-orphan",
    )

    @property
    def has_password(self) -> bool:
        """False for accounts created through Google that never set a password."""
        return self.hashed_password is not None

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email})>"
