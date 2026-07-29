"""
Telegram schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class TelegramUserResponse(BaseModel):
    """Schema for Telegram user response."""

    id: int
    user_id: int
    telegram_id: str
    telegram_username: Optional[str] = None
    telegram_first_name: Optional[str] = None
    telegram_last_name: Optional[str] = None
    language_code: str
    notifications_enabled: bool
    reminder_time: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TelegramWebhookUpdate(BaseModel):
    """Schema for Telegram webhook update."""

    update_id: int
    message: Optional[dict] = None
    callback_query: Optional[dict] = None
