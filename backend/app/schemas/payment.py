"""
Pydantic schemas for payments and subscriptions.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PaymentConfigResponse(BaseModel):
    """Public payment configuration for the frontend."""

    publishable_key: Optional[str] = None
    premium_price_id: Optional[str] = None
    payments_enabled: bool = False
    currency: str = "usd"


class CheckoutSessionRequest(BaseModel):
    """Request to start a premium checkout."""

    success_url: Optional[str] = Field(
        default=None, description="Override the post-payment redirect URL"
    )
    cancel_url: Optional[str] = Field(
        default=None, description="Override the cancelled-payment redirect URL"
    )


class CheckoutSessionResponse(BaseModel):
    """Stripe Checkout session handle for the frontend to redirect to."""

    checkout_url: str
    session_id: str


class PortalSessionResponse(BaseModel):
    """Stripe billing portal session."""

    portal_url: str


class SubscriptionResponse(BaseModel):
    """Current subscription state for the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    status: str = "inactive"
    plan: str = "free"
    is_premium: bool = False
    interval: Optional[str] = None
    amount: float = 0.0
    currency: str = "usd"
    current_period_end: Optional[datetime] = None
    days_until_renewal: Optional[int] = None
    cancel_at_period_end: bool = False
    canceled_at: Optional[datetime] = None


class PaymentResponse(BaseModel):
    """A single billing-history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    currency: str
    status: str
    payment_type: str
    description: Optional[str] = None
    receipt_url: Optional[str] = None
    created_at: datetime
    paid_at: Optional[datetime] = None


class UsageResponse(BaseModel):
    """Current usage against free-tier limits."""

    plan: str
    is_premium: bool
    quizzes_today: int
    quiz_daily_limit: Optional[int] = None
    documents_count: int
    document_limit: Optional[int] = None
    quiz_remaining_today: Optional[int] = None
    uploads_remaining: Optional[int] = None


class CancelSubscriptionRequest(BaseModel):
    """Request to cancel the active subscription."""

    reason: Optional[str] = Field(default=None, max_length=500)
