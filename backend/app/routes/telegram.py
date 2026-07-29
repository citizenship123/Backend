"""
Telegram Bot Routes - FastAPI webhook and management endpoints.

Provides:
- Webhook endpoint for Telegram updates
- Bot management endpoints (set webhook, get info)
- Auth linking endpoints
- User preferences endpoints
"""

import logging
import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models.telegram import TelegramUser
from ..models.user import User
from ..services.auth import get_current_user_required
from ..services.link_codes import (
    LINK_CODE_TTL_SECONDS,
    consume_link_code,
    create_link_code,
)
from ..services.telegram_bot import telegram_bot

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telegram", tags=["Telegram Bot"])


# ============================================================================
# Request/Response Models
# ============================================================================


class WebhookRequest(BaseModel):
    """Telegram webhook update payload."""

    update_id: int
    message: Optional[dict] = None
    callback_query: Optional[dict] = None
    edited_message: Optional[dict] = None
    channel_post: Optional[dict] = None
    edited_channel_post: Optional[dict] = None
    inline_query: Optional[dict] = None
    chosen_inline_result: Optional[dict] = None
    shipping_query: Optional[dict] = None
    pre_checkout_query: Optional[dict] = None
    poll: Optional[dict] = None
    poll_answer: Optional[dict] = None
    my_chat_member: Optional[dict] = None
    chat_member: Optional[dict] = None
    chat_join_request: Optional[dict] = None


class SetWebhookRequest(BaseModel):
    """Request to set the Telegram webhook."""

    webhook_url: Optional[str] = Field(
        default=None,
        description="Webhook URL. If not provided, uses TELEGRAM_WEBHOOK_URL from settings.",
    )


class LinkAccountRequest(BaseModel):
    """Request to link a Telegram account with an Ilm AI account."""

    telegram_id: str = Field(..., description="Telegram user ID")
    link_code: str = Field(..., description="Unique linking code from the app")
    user_email: Optional[str] = Field(None, description="User email for verification")


class UpdatePreferencesRequest(BaseModel):
    """Request to update Telegram user preferences."""

    language_code: Optional[str] = Field(
        default=None, max_length=10, description="Preferred language (en, uz, ru)"
    )
    reminder_time: Optional[str] = Field(
        default=None, max_length=10, description="Daily reminder time in HH:MM format"
    )
    notifications_enabled: Optional[bool] = Field(
        default=None, description="Enable/disable notifications"
    )


class BotInfoResponse(BaseModel):
    """Response with bot information."""

    bot_id: int
    bot_username: str
    bot_first_name: str
    is_bot: bool
    can_join_groups: bool
    can_read_all_group_messages: bool
    supports_inline_queries: bool
    webhook_url: Optional[str]
    webhook_pending_updates: int
    is_configured: bool


class TelegramUserResponse(BaseModel):
    """Response with Telegram user information."""

    telegram_id: str
    telegram_username: Optional[str]
    telegram_first_name: Optional[str]
    telegram_last_name: Optional[str]
    language_code: str
    notifications_enabled: bool
    reminder_time: Optional[str]
    is_active: bool
    last_interaction_at: Optional[datetime]
    linked_user_id: Optional[int]
    linked_email: Optional[str]
    current_streak: int
    best_streak: int


# ============================================================================
# Webhook Endpoint
# ============================================================================


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
):
    """
    Telegram webhook endpoint.

    Receives updates from Telegram and processes them asynchronously.
    """
    try:
        # Get the update payload
        update_data = await request.json()

        # Log the update for debugging
        logger.debug(f"Received Telegram webhook update: {update_data.get('update_id')}")

        # Process the update in the background
        background_tasks.add_task(process_telegram_update, update_data, db)

        # Return immediately to acknowledge receipt
        return {"status": "ok"}

    except Exception as e:
        logger.error(f"Error processing Telegram webhook: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram webhook processing failed.",
        ) from e


async def process_telegram_update(update_data: dict, db: Session):
    """Process a Telegram update in the background."""
    try:
        await telegram_bot.process_update(update_data)
    except Exception as e:
        logger.error(f"Error processing Telegram update: {e}")


# ============================================================================
# Bot Management Endpoints
# ============================================================================


@router.get("/info", response_model=BotInfoResponse)
async def get_bot_info():
    """
    Get information about the Telegram bot.

    Returns bot details, webhook status, and configuration status.
    """
    if not settings.telegram_bot_token:
        return BotInfoResponse(
            bot_id=0,
            bot_username="not_configured",
            bot_first_name="Not Configured",
            is_bot=False,
            can_join_groups=False,
            can_read_all_group_messages=False,
            supports_inline_queries=False,
            webhook_url=None,
            webhook_pending_updates=0,
            is_configured=False,
        )

    try:
        await telegram_bot.initialize()

        # Get bot info
        bot = await telegram_bot.application.bot.get_me()

        # Get webhook info
        webhook_info = await telegram_bot.application.bot.get_webhook_info()

        return BotInfoResponse(
            bot_id=bot.id,
            bot_username=bot.username,
            bot_first_name=bot.first_name,
            is_bot=bot.is_bot,
            can_join_groups=bot.can_join_groups,
            can_read_all_group_messages=bot.can_read_all_group_messages,
            supports_inline_queries=bot.supports_inline_queries,
            webhook_url=webhook_info.url if webhook_info.url != "" else None,
            webhook_pending_updates=webhook_info.pending_update_count,
            is_configured=True,
        )

    except Exception as e:
        logger.error(f"Error getting bot info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram bot information is unavailable.",
        ) from e


def require_superuser(current_user: User = Depends(get_current_user_required)) -> User:
    """Dependency that restricts an endpoint to admin users."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


@router.post("/webhook/set")
async def set_webhook(
    request: SetWebhookRequest,
    _admin: User = Depends(require_superuser),
):
    """
    Set the Telegram webhook URL (admin only).

    This should be called during deployment to configure the webhook.
    The webhook URL should be: https://your-domain.com/api/v1/telegram/webhook
    """
    if not settings.telegram_bot_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram bot is not configured. Set TELEGRAM_BOT_TOKEN in environment.",
        )

    webhook_url = request.webhook_url or settings.telegram_webhook_url

    if not webhook_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No webhook URL provided. Set TELEGRAM_WEBHOOK_URL in settings or provide in request.",
        )

    try:
        await telegram_bot.start_webhook(webhook_url)

        return {
            "status": "success",
            "message": f"Webhook set to: {webhook_url}",
            "webhook_url": webhook_url,
        }

    except Exception as e:
        logger.error(f"Error setting webhook: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram webhook configuration failed.",
        ) from e


@router.post("/webhook/delete")
async def delete_webhook(_admin: User = Depends(require_superuser)):
    """
    Delete the Telegram webhook (admin only).

    Use this to switch from webhook mode to polling mode (for development).
    """
    if not settings.telegram_bot_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram bot is not configured.",
        )

    try:
        await telegram_bot.stop_webhook()

        return {
            "status": "success",
            "message": "Webhook deleted successfully",
        }

    except Exception as e:
        logger.error(f"Error deleting webhook: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram webhook removal failed.",
        ) from e


# ============================================================================
# Account Linking Endpoints
# ============================================================================


@router.post("/link")
async def link_account(
    request: LinkAccountRequest,
    db=Depends(get_db),
):
    """
    Link a Telegram account with an Ilm AI account using a one-time link code.

    The user requests a link code from the web app (POST /link/generate-code,
    authenticated), then redeems it here or by sending it to the bot.
    """
    user_id = consume_link_code(request.link_code)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired link code. Generate a new one in the Ilm AI app.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # Find or create the Telegram user
    telegram_user = (
        db.query(TelegramUser).filter(TelegramUser.telegram_id == request.telegram_id).first()
    )

    if telegram_user:
        # Update the existing link
        telegram_user.user_id = user.id
        telegram_user.is_active = True
        db.commit()
        db.refresh(telegram_user)
    else:
        # Create new Telegram user
        telegram_user = TelegramUser(
            user_id=user.id,
            telegram_id=request.telegram_id,
            language_code=user.preferred_language or "en",
        )
        db.add(telegram_user)
        db.commit()
        db.refresh(telegram_user)

    logger.info(f"Linked Telegram {request.telegram_id} to user {user.email}")

    return {
        "status": "success",
        "message": "Account linked successfully",
        "telegram_id": request.telegram_id,
        "user_email": user.email,
    }


@router.post("/link/generate-code")
async def generate_link_code(
    current_user: User = Depends(get_current_user_required),
):
    """
    Generate a one-time link code for the authenticated user.

    Send the code to the bot (or open the returned deep link) to complete
    linking. Codes expire after 5 minutes and can only be used once.
    """
    link_code = create_link_code(current_user.id)

    # Build a t.me deep link when the bot is available so the frontend can
    # offer one-tap linking (/start <code>).
    deep_link = None
    bot_username = None
    if settings.telegram_bot_token:
        try:
            await telegram_bot.initialize()
            bot = await telegram_bot.application.bot.get_me()
            bot_username = bot.username
            deep_link = f"https://t.me/{bot_username}?start={link_code}"
        except Exception as e:
            logger.warning(f"Could not resolve bot username for deep link: {e}")

    return {
        "status": "success",
        "link_code": link_code,
        "expires_in": LINK_CODE_TTL_SECONDS,
        "bot_username": bot_username,
        "deep_link": deep_link,
        "instructions": (
            "Open the deep link, or send this code to the bot in Telegram, "
            "to connect your account."
        ),
    }


@router.get("/link/me")
async def get_my_link_status(
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """Get the Telegram link status for the authenticated user."""
    telegram_user = (
        db.query(TelegramUser)
        .filter(TelegramUser.user_id == current_user.id, TelegramUser.is_active == True)
        .first()
    )

    if not telegram_user:
        return {"is_linked": False, "telegram_username": None, "telegram_id": None}

    return {
        "is_linked": True,
        "telegram_username": telegram_user.telegram_username,
        "telegram_id": telegram_user.telegram_id,
    }


@router.delete("/link/me")
async def unlink_my_account(
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """Unlink the authenticated user's Telegram account."""
    telegram_user = db.query(TelegramUser).filter(TelegramUser.user_id == current_user.id).first()

    if not telegram_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No linked Telegram account found.",
        )

    telegram_user.is_active = False
    db.commit()

    return {"status": "success", "message": "Telegram account unlinked."}


# ============================================================================
# User Preferences Endpoints
# ============================================================================


def _get_owned_telegram_user(telegram_id: str, current_user: User, db) -> TelegramUser:
    """Load a TelegramUser, enforcing that it belongs to the caller."""
    telegram_user = db.query(TelegramUser).filter(TelegramUser.telegram_id == telegram_id).first()

    if not telegram_user or (
        telegram_user.user_id != current_user.id and not current_user.is_superuser
    ):
        # 404 (not 403) so callers can't probe which telegram_ids exist
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Telegram user not found",
        )
    return telegram_user


@router.get("/user/{telegram_id}", response_model=TelegramUserResponse)
async def get_user_info(
    telegram_id: str,
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """
    Get Telegram user information and preferences (owner only).
    """
    telegram_user = _get_owned_telegram_user(telegram_id, current_user, db)

    # Get streak info
    current_streak = 0
    best_streak = 0
    if telegram_user.streak:
        current_streak = telegram_user.streak.current_streak
        best_streak = telegram_user.streak.best_streak

    return TelegramUserResponse(
        telegram_id=telegram_user.telegram_id,
        telegram_username=telegram_user.telegram_username,
        telegram_first_name=telegram_user.telegram_first_name,
        telegram_last_name=telegram_user.telegram_last_name,
        language_code=telegram_user.language_code,
        notifications_enabled=telegram_user.notifications_enabled,
        reminder_time=telegram_user.reminder_time,
        is_active=telegram_user.is_active,
        last_interaction_at=telegram_user.last_interaction_at,
        linked_user_id=telegram_user.user_id,
        linked_email=telegram_user.user.email if telegram_user.user else None,
        current_streak=current_streak,
        best_streak=best_streak,
    )


@router.patch("/user/{telegram_id}/preferences")
async def update_preferences(
    telegram_id: str,
    request: UpdatePreferencesRequest,
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """
    Update Telegram user preferences (owner only).

    Allows updating language, reminder time, and notification settings.
    """
    telegram_user = _get_owned_telegram_user(telegram_id, current_user, db)

    # Update fields
    if request.language_code is not None:
        if request.language_code not in ["en", "uz", "ru"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid language code. Supported: en, uz, ru",
            )
        telegram_user.language_code = request.language_code

    if request.reminder_time is not None:
        # Validate HH:MM format
        try:
            from datetime import datetime

            datetime.strptime(request.reminder_time, "%H:%M")
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid time format. Use HH:MM (24-hour format)",
            )
        telegram_user.reminder_time = request.reminder_time
        telegram_user.notifications_enabled = True

    if request.notifications_enabled is not None:
        telegram_user.notifications_enabled = request.notifications_enabled

    db.commit()
    db.refresh(telegram_user)

    return {
        "status": "success",
        "message": "Preferences updated successfully",
        "preferences": {
            "language_code": telegram_user.language_code,
            "reminder_time": telegram_user.reminder_time,
            "notifications_enabled": telegram_user.notifications_enabled,
        },
    }


@router.delete("/user/{telegram_id}/unlink")
async def unlink_account(
    telegram_id: str,
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
):
    """
    Unlink a Telegram account from the Ilm AI account (owner only).

    This deactivates the Telegram user but doesn't delete the data.
    """
    telegram_user = _get_owned_telegram_user(telegram_id, current_user, db)

    telegram_user.is_active = False
    db.commit()

    return {
        "status": "success",
        "message": "Account unlinked successfully",
    }


# ============================================================================
# Reminder Management Endpoints
# ============================================================================


@router.post("/reminders/send")
async def send_reminders_manually(
    background_tasks: BackgroundTasks,
    _admin: User = Depends(require_superuser),
):
    """
    Manually trigger sending of daily reminders (admin only).

    This is useful for testing or for sending reminders outside of the scheduled time.
    """
    if not settings.telegram_bot_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram bot is not configured.",
        )

    background_tasks.add_task(trigger_reminders)

    return {
        "status": "success",
        "message": "Reminder sending initiated",
    }


async def trigger_reminders():
    """Background task to send reminders."""
    try:
        sent = await telegram_bot.send_daily_reminders()
        logger.info(f"Manually triggered sending of {sent} reminders")
    except Exception as e:
        logger.error(f"Error sending manual reminders: {e}")


# ============================================================================
# Health Check
# ============================================================================


@router.get("/health")
async def telegram_health():
    """
    Health check for Telegram bot integration.
    """
    is_configured = settings.telegram_bot_token is not None

    return {
        "status": "healthy" if is_configured else "not_configured",
        "bot_configured": is_configured,
        "webhook_url": settings.telegram_webhook_url,
    }
