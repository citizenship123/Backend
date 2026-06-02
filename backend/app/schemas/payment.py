"""
Payment schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SubscriptionResponse(BaseModel):
    """Schema for subscription response."""
    id: int
    user_id: int
    stripe_subscription_id: Optional[str] = None
    status: str
    plan_type: str
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaymentResponse(BaseModel):
    """Schema for payment response."""
    id: int
    user_id: int
    amount: float
    currency: str
    status: str
    stripe_payment_intent_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CheckoutSessionCreate(BaseModel):
    """Schema for creating a checkout session."""
    price_id: str
    success_url: str
    cancel_url: str
    quantity: int = 1