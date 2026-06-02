"""
Payment service for Stripe integration.
"""

from typing import Optional

from sqlalchemy.orm import Session

from ..config import settings
from ..models.payment import Payment, PaymentStatus, Subscription


class PaymentService:
    """Service for managing payments and subscriptions."""

    def __init__(self):
        self.stripe_available = bool(settings.stripe_secret_key)

    def create_subscription(self, user_id: int, plan_type: str, db: Session) -> Subscription:
        """Create a new subscription for a user."""
        subscription = Subscription(
            user_id=user_id,
            plan_type=plan_type,
            status="active",
        )
        db.add(subscription)
        db.commit()
        db.refresh(subscription)
        return subscription

    def create_payment(
        self,
        user_id: int,
        amount: float,
        currency: str,
        payment_intent_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Payment:
        """Record a payment."""
        payment = Payment(
            user_id=user_id,
            amount=amount,
            currency=currency,
            status=PaymentStatus.PENDING,
            stripe_payment_intent_id=payment_intent_id,
        )
        if db:
            db.add(payment)
            db.commit()
            db.refresh(payment)
        return payment

    def get_user_subscription(self, user_id: int, db: Session) -> Optional[Subscription]:
        """Get a user's current subscription."""
        return (
            db.query(Subscription)
            .filter(
                Subscription.user_id == user_id,
                Subscription.status == "active",
            )
            .first()
        )


def get_payment_service() -> PaymentService:
    """Dependency to get PaymentService instance."""
    return PaymentService()