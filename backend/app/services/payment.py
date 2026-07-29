"""
Stripe payment and subscription service.

Handles checkout session creation, webhook-driven subscription lifecycle,
cancellation, and billing history. All state is mirrored into the local
Subscription/Payment tables so the app never has to call Stripe on the
hot path — webhooks keep the mirror fresh.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..config import settings
from ..models.payment import Payment, PaymentStatus, Subscription
from ..models.user import User, UserRole

logger = logging.getLogger(__name__)

try:
    import stripe
except ImportError:  # pragma: no cover
    stripe = None


def _configured(value: Optional[str]) -> bool:
    """True when an env value is set and not a .env.example placeholder."""
    return bool(value) and "your-" not in value


def payments_enabled() -> bool:
    return bool(stripe) and _configured(settings.stripe_secret_key)


def _require_stripe() -> None:
    if not payments_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payments are not configured on this server.",
        )
    stripe.api_key = settings.stripe_secret_key


def _from_epoch(ts: Optional[int]) -> Optional[datetime]:
    """Stripe epoch seconds -> naive UTC datetime (matches column storage)."""
    if not ts:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)


def _safe_redirect_url(candidate: Optional[str], fallback: str) -> str:
    """Only allow checkout redirects back to the configured frontend origin."""
    if not candidate:
        return fallback
    expected = urlparse(settings.frontend_url)
    parsed = urlparse(candidate)
    if (
        parsed.scheme not in ("http", "https")
        or parsed.scheme != expected.scheme
        or parsed.netloc != expected.netloc
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Checkout redirect URL must use the configured frontend origin.",
        )
    return candidate


class PaymentService:
    def __init__(self, db: Session):
        self.db = db

    # --- Local mirror helpers -------------------------------------------------

    def get_or_create_subscription(self, user: User) -> Subscription:
        sub = self.db.query(Subscription).filter(Subscription.user_id == user.id).first()
        if not sub:
            sub = Subscription(user_id=user.id, status="inactive")
            self.db.add(sub)
            self.db.commit()
            self.db.refresh(sub)
        return sub

    def _get_or_create_customer_id(self, user: User) -> str:
        sub = self.get_or_create_subscription(user)
        if sub.stripe_customer_id:
            return sub.stripe_customer_id
        customer = stripe.Customer.create(
            email=user.email,
            name=user.full_name or user.email,
            metadata={"user_id": str(user.id)},
        )
        sub.stripe_customer_id = customer.id
        self.db.commit()
        return customer.id

    # --- Checkout / portal ----------------------------------------------------

    def create_checkout_session(
        self,
        user: User,
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
    ) -> dict:
        _require_stripe()
        if not _configured(settings.stripe_premium_price_id):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Premium price is not configured.",
            )
        if user.is_premium:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You already have an active Premium subscription.",
            )

        frontend = settings.frontend_url.rstrip("/")
        session = stripe.checkout.Session.create(
            customer=self._get_or_create_customer_id(user),
            mode="subscription",
            line_items=[{"price": settings.stripe_premium_price_id, "quantity": 1}],
            success_url=_safe_redirect_url(
                success_url,
                f"{frontend}/pricing?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
            ),
            cancel_url=_safe_redirect_url(cancel_url, f"{frontend}/pricing?checkout=cancelled"),
            client_reference_id=str(user.id),
            allow_promotion_codes=True,
        )
        return {"checkout_url": session.url, "session_id": session.id}

    def create_portal_session(self, user: User) -> dict:
        _require_stripe()
        sub = self.get_or_create_subscription(user)
        if not sub.stripe_customer_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No billing account yet — subscribe first.",
            )
        session = stripe.billing_portal.Session.create(
            customer=sub.stripe_customer_id,
            return_url=f"{settings.frontend_url.rstrip('/')}/pricing",
        )
        return {"portal_url": session.url}

    # --- Cancellation ---------------------------------------------------------

    def cancel_subscription(self, user: User, reason: Optional[str] = None) -> Subscription:
        _require_stripe()
        sub = self.get_or_create_subscription(user)
        if not sub.stripe_subscription_id or sub.status not in ("active", "trialing"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active subscription to cancel.",
            )
        stripe.Subscription.modify(sub.stripe_subscription_id, cancel_at_period_end=True)
        sub.cancel_at_period_end = True
        sub.canceled_at = datetime.now(timezone.utc).replace(tzinfo=None)
        sub.cancellation_reason = reason
        self.db.commit()
        self.db.refresh(sub)
        return sub

    def resume_subscription(self, user: User) -> Subscription:
        _require_stripe()
        sub = self.get_or_create_subscription(user)
        if not sub.stripe_subscription_id or not sub.cancel_at_period_end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pending cancellation to resume.",
            )
        stripe.Subscription.modify(sub.stripe_subscription_id, cancel_at_period_end=False)
        sub.cancel_at_period_end = False
        sub.canceled_at = None
        sub.cancellation_reason = None
        self.db.commit()
        self.db.refresh(sub)
        return sub

    # --- Webhook --------------------------------------------------------------

    def handle_webhook(self, payload: bytes, signature: str) -> dict:
        _require_stripe()
        if not settings.stripe_webhook_secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Webhook secret is not configured.",
            )
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, settings.stripe_webhook_secret
            )
        except (ValueError, stripe.error.SignatureVerificationError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid webhook payload: {exc}",
            )

        handler = {
            "checkout.session.completed": self._on_checkout_completed,
            "customer.subscription.created": self._on_subscription_event,
            "customer.subscription.updated": self._on_subscription_event,
            "customer.subscription.deleted": self._on_subscription_deleted,
            "invoice.payment_succeeded": self._on_invoice_paid,
            "invoice.payment_failed": self._on_invoice_failed,
        }.get(event["type"])

        if handler:
            handler(event["data"]["object"])
            logger.info("Stripe webhook handled: %s", event["type"])
        else:
            logger.debug("Stripe webhook ignored: %s", event["type"])
        return {"received": True, "type": event["type"]}

    def _find_subscription_by_customer(self, customer_id: str) -> Optional[Subscription]:
        return (
            self.db.query(Subscription)
            .filter(Subscription.stripe_customer_id == customer_id)
            .first()
        )

    def _sync_role(self, sub: Subscription) -> None:
        user = self.db.query(User).filter(User.id == sub.user_id).first()
        if not user or user.role == UserRole.ADMIN:
            return
        user.role = UserRole.PREMIUM if sub.status in ("active", "trialing") else UserRole.FREE

    def _on_checkout_completed(self, session) -> None:
        user_id = int(session.get("client_reference_id") or 0)
        sub = None
        if user_id:
            sub = self.db.query(Subscription).filter(Subscription.user_id == user_id).first()
        if not sub and session.get("customer"):
            sub = self._find_subscription_by_customer(session["customer"])
        if not sub:
            logger.warning("checkout.session.completed for unknown user/customer")
            return
        sub.stripe_customer_id = session.get("customer") or sub.stripe_customer_id
        sub.stripe_subscription_id = session.get("subscription") or sub.stripe_subscription_id
        # Activate immediately; subscription.updated will fill in period details.
        sub.status = "active"
        self._sync_role(sub)
        self.db.commit()

    def _on_subscription_event(self, stripe_sub) -> None:
        sub = self._find_subscription_by_customer(stripe_sub.get("customer", ""))
        if not sub:
            return
        sub.stripe_subscription_id = stripe_sub.get("id") or sub.stripe_subscription_id
        sub.status = stripe_sub.get("status") or sub.status
        sub.cancel_at_period_end = bool(stripe_sub.get("cancel_at_period_end"))
        sub.current_period_start = _from_epoch(stripe_sub.get("current_period_start"))
        sub.current_period_end = _from_epoch(stripe_sub.get("current_period_end"))
        sub.trial_start = _from_epoch(stripe_sub.get("trial_start"))
        sub.trial_end = _from_epoch(stripe_sub.get("trial_end"))
        items = (stripe_sub.get("items") or {}).get("data") or []
        if items:
            price = items[0].get("price") or {}
            sub.price_id = price.get("id")
            sub.interval = (price.get("recurring") or {}).get("interval")
            if price.get("unit_amount") is not None:
                sub.amount = price["unit_amount"] / 100.0
            sub.currency = price.get("currency") or sub.currency
        self._sync_role(sub)
        self.db.commit()

    def _on_subscription_deleted(self, stripe_sub) -> None:
        sub = self._find_subscription_by_customer(stripe_sub.get("customer", ""))
        if not sub:
            return
        sub.status = "canceled"
        sub.canceled_at = datetime.now(timezone.utc).replace(tzinfo=None)
        self._sync_role(sub)
        self.db.commit()

    def _record_payment(self, invoice, payment_status: PaymentStatus) -> None:
        invoice_id = invoice.get("id")
        if invoice_id:
            existing = (
                self.db.query(Payment).filter(Payment.stripe_invoice_id == invoice_id).first()
            )
            if existing:
                existing.status = payment_status
                if payment_status == PaymentStatus.COMPLETED and not existing.paid_at:
                    existing.paid_at = datetime.now(timezone.utc).replace(tzinfo=None)
                self.db.commit()
                return
        sub = self._find_subscription_by_customer(invoice.get("customer", ""))
        if not sub:
            return
        payment = Payment(
            user_id=sub.user_id,
            subscription_id=sub.id,
            stripe_invoice_id=invoice_id,
            amount=(invoice.get("amount_paid") or invoice.get("amount_due") or 0) / 100.0,
            currency=invoice.get("currency") or "usd",
            status=payment_status,
            payment_type="subscription",
            description="Ilm AI Premium subscription",
            receipt_url=invoice.get("hosted_invoice_url"),
            receipt_number=invoice.get("number"),
            paid_at=(
                datetime.now(timezone.utc).replace(tzinfo=None)
                if payment_status == PaymentStatus.COMPLETED
                else None
            ),
            metadata_json=json.dumps({"billing_reason": invoice.get("billing_reason")}),
        )
        self.db.add(payment)
        self.db.commit()

    def _on_invoice_paid(self, invoice) -> None:
        self._record_payment(invoice, PaymentStatus.COMPLETED)

    def _on_invoice_failed(self, invoice) -> None:
        self._record_payment(invoice, PaymentStatus.FAILED)

    # --- Read side --------------------------------------------------------

    def subscription_summary(self, user: User) -> dict:
        sub = self.db.query(Subscription).filter(Subscription.user_id == user.id).first()
        if not sub:
            return {"status": "inactive", "plan": "free", "is_premium": user.is_premium}
        days = None
        if sub.current_period_end:
            delta = sub.current_period_end - datetime.now(timezone.utc).replace(tzinfo=None)
            days = max(0, delta.days)
        return {
            "status": sub.status,
            "plan": "premium" if sub.is_active else "free",
            "is_premium": user.is_premium,
            "interval": sub.interval,
            "amount": sub.amount,
            "currency": sub.currency,
            "current_period_end": sub.current_period_end,
            "days_until_renewal": days,
            "cancel_at_period_end": sub.cancel_at_period_end,
            "canceled_at": sub.canceled_at,
        }

    def billing_history(self, user: User, limit: int = 50) -> list:
        return (
            self.db.query(Payment)
            .filter(Payment.user_id == user.id)
            .order_by(Payment.created_at.desc())
            .limit(limit)
            .all()
        )
