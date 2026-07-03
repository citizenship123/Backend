"""
Payment and subscription routes (Stripe).

Checkout, webhook-driven premium activation, subscription management,
billing history, and free-tier usage.
"""

from typing import List

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models.user import User
from ..schemas.payment import (
    CancelSubscriptionRequest,
    CheckoutSessionRequest,
    CheckoutSessionResponse,
    PaymentConfigResponse,
    PaymentResponse,
    PortalSessionResponse,
    SubscriptionResponse,
    UsageResponse,
)
from ..services import tiers
from ..services.auth import get_current_user_required
from ..services.payment import PaymentService, payments_enabled

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get("/config", response_model=PaymentConfigResponse)
async def payment_config():
    """Public payment configuration (safe to expose)."""
    enabled = payments_enabled()
    return PaymentConfigResponse(
        publishable_key=settings.stripe_publishable_key if enabled else None,
        premium_price_id=settings.stripe_premium_price_id if enabled else None,
        payments_enabled=enabled,
    )


@router.get("/usage", response_model=UsageResponse)
async def current_usage(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Current usage against free-tier limits."""
    return tiers.usage_summary(db, current_user)


@router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout(
    request: CheckoutSessionRequest,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Create a Stripe Checkout session for the Premium subscription."""
    service = PaymentService(db)
    return service.create_checkout_session(
        current_user, success_url=request.success_url, cancel_url=request.cancel_url
    )


@router.post("/portal", response_model=PortalSessionResponse)
async def create_portal(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Open the Stripe billing portal for invoices and payment methods."""
    return PaymentService(db).create_portal_session(current_user)


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Current subscription state."""
    return PaymentService(db).subscription_summary(current_user)


@router.post("/subscription/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(
    request: CancelSubscriptionRequest,
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Cancel at period end — premium stays active until the paid period ends."""
    service = PaymentService(db)
    service.cancel_subscription(current_user, reason=request.reason)
    return service.subscription_summary(current_user)


@router.post("/subscription/resume", response_model=SubscriptionResponse)
async def resume_subscription(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Undo a pending cancellation."""
    service = PaymentService(db)
    service.resume_subscription(current_user)
    return service.subscription_summary(current_user)


@router.get("/history", response_model=List[PaymentResponse])
async def billing_history(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Billing history, newest first."""
    return PaymentService(db).billing_history(current_user)


@router.post("/webhook", status_code=status.HTTP_200_OK, include_in_schema=False)
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(default="", alias="Stripe-Signature"),
    db: Session = Depends(get_db),
):
    """Stripe webhook — activates premium instantly after successful payment."""
    payload = await request.body()
    return PaymentService(db).handle_webhook(payload, stripe_signature)
