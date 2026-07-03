"""
Conversation models for AI chat functionality.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import (
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from .document import Document
    from .user import User


class MessageRole(str, Enum):
    """Message role enumeration."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class Conversation(Base):
    """Conversation session for AI chat."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Conversation metadata
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Context
    context_documents: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )  # JSON with document IDs and chunk references

    # Settings
    model: Mapped[str] = mapped_column(String(50), default="gpt-4o-mini")
    temperature: Mapped[float] = mapped_column(Float, default=0.7)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2000)

    # Mode
    mode: Mapped[str] = mapped_column(
        String(20), default="chat"
    )  # chat, quiz, learning_plan, socratic

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Token tracking
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, title={self.title})>"

    @property
    def message_count(self) -> int:
        """Get total message count."""
        return len(self.messages)


class Message(Base):
    """Individual message in a conversation."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Message content
    role: Mapped[MessageRole] = mapped_column(SQLEnum(MessageRole), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # For assistant messages - retrieval context
    retrieved_chunks: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )  # JSON with chunk references and scores

    # Sources cited
    sources: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )  # JSON with document references

    # Token tracking
    token_count: Mapped[int] = mapped_column(Integer, default=0)

    # Model info
    model: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Quality metrics
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    retrieval_quality: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # high, medium, low

    # Feedback
    user_feedback: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # thumbs_up, thumbs_down
    feedback_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")

    def __repr__(self) -> str:
        return f"<Message(id={self.id}, role={self.role})>"

    class Config:
        """SQLAlchemy model config."""

        indexes = [
            ("conversation_id", "created_at"),
        ]
