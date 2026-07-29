"""
Conversation schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ConversationCreate(BaseModel):
    """Schema for creating a conversation."""

    title: Optional[str] = None
    document_ids: Optional[list[int]] = None

    model_config = ConfigDict(from_attributes=True)


class ConversationResponse(BaseModel):
    """Schema for conversation response."""

    id: int
    title: Optional[str] = None
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageCreate(BaseModel):
    """Schema for creating a message."""

    content: str
    role: str = "user"


class MessageResponse(BaseModel):
    """Schema for message response."""

    id: int
    conversation_id: int
    content: str
    role: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatRequest(BaseModel):
    """Schema for chat request."""

    conversation_id: Optional[int] = None
    message: str
    document_ids: Optional[list[int]] = None


class ChatResponse(BaseModel):
    """Schema for chat response."""

    message: str
    conversation_id: int
    citations: Optional[list[dict]] = None
