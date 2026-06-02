"""
Telegram bot integration models.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from .user import User


class TelegramUser(Base):
    """Telegram user linked to a platform user."""

    __tablename__ = "telegram_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Telegram info
    telegram_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    telegram_username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    telegram_first_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    telegram_last_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Bot state
    language_code: Mapped[str] = mapped_column(String(10), default="en")

    # Notifications
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    reminder_time: Mapped[Optional[str]] = mapped_column(
        String(10), nullable=True
    )  # HH:MM format

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_interaction_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="telegram_users")
    reminders: Mapped[list["TelegramReminder"]] = relationship(
        "TelegramReminder", back_populates="telegram_user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<TelegramUser(id={self.id}, telegram_id={self.telegram_id})>"


class TelegramReminder(Base):
    """Reminder messages sent via Telegram bot."""

    __tablename__ = "telegram_reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    telegram_user_id: Mapped[int] = mapped_column(
        ForeignKey("telegram_users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Reminder type
    reminder_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # daily, quiz, streak, plan

    # Content
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Scheduling
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Status
    status: Mapped[str] = mapped_column(
        String(20), default="pending"
    )  # pending, sent, failed, skipped

    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)

    # Related entities
    quiz_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    plan_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    plan_day_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    telegram_user: Mapped["TelegramUser"] = relationship(
        "TelegramUser", back_populates="reminders"
    )

    def __repr__(self) -> str:
        return f"<TelegramReminder(id={self.id}, type={self.reminder_type})>"


class TelegramStreak(Base):
    """Tracks user learning streaks for gamification."""

    __tablename__ = "telegram_streaks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    telegram_user_id: Mapped[int] = mapped_column(
        ForeignKey("telegram_users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Streak data
    current_streak: Mapped[int] = mapped_column(Integer, default=0)
    best_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_activity_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Streak history (jsonb for efficient storage of daily activity)
    # Format: {"2024-01-01": true, "2024-01-02": true, ...}
    activity_log: Mapped[Optional[dict]] = mapped_column(
        String, nullable=True
    )  # Stored as JSON string

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    telegram_user: Mapped["TelegramUser"] = relationship(
        "TelegramUser", back_populates="streak"
    )

    def __repr__(self) -> str:
        return f"<TelegramStreak(id={self.id}, current_streak={self.current_streak})>"


# Update TelegramUser to include streak relationship
TelegramUser.streak = relationship(
    "TelegramStreak",
    back_populates="telegram_user",
    uselist=False,
    cascade="all, delete-orphan",
)
