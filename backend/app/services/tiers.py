"""
Free-tier limits and usage tracking.

Free tier: 3 quiz sessions per day, up to 5 uploaded documents.
Premium (active subscription or PREMIUM/ADMIN role): unlimited.

Enforcement is gated behind settings.enforce_free_tier — while it is False
(the launch default), every user gets full access so the product can grow
an audience before the paywall goes up.
"""

from datetime import datetime, time, timezone

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..models.document import Document
from ..models.quiz import QuizAttempt
from ..models.user import User

FREE_QUIZ_SESSIONS_PER_DAY = 3
FREE_DOCUMENT_LIMIT = 5


def _today_start_utc() -> datetime:
    """Start of the current UTC day as a naive datetime (matches column storage)."""
    now = datetime.now(timezone.utc)
    return datetime.combine(now.date(), time.min)


def quizzes_started_today(db: Session, user_id: int) -> int:
    return (
        db.query(func.count(QuizAttempt.id))
        .filter(
            QuizAttempt.user_id == user_id,
            QuizAttempt.started_at >= _today_start_utc(),
        )
        .scalar()
        or 0
    )


def documents_count(db: Session, user_id: int) -> int:
    return db.query(func.count(Document.id)).filter(Document.user_id == user_id).scalar() or 0


def enforce_quiz_quota(db: Session, user: User) -> None:
    """Raise 402 when a free user has used today's quiz sessions."""
    if not settings.enforce_free_tier or user.is_premium:
        return
    used = quizzes_started_today(db, user.id)
    if used >= FREE_QUIZ_SESSIONS_PER_DAY:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Free plan includes {FREE_QUIZ_SESSIONS_PER_DAY} quiz sessions per day. "
                "Upgrade to Premium for unlimited quizzes."
            ),
        )


def enforce_upload_quota(db: Session, user: User) -> None:
    """Raise 402 when a free user already has the maximum number of documents."""
    if not settings.enforce_free_tier or user.is_premium:
        return
    count = documents_count(db, user.id)
    if count >= FREE_DOCUMENT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Free plan includes up to {FREE_DOCUMENT_LIMIT} documents. "
                "Delete a document or upgrade to Premium for unlimited uploads."
            ),
        )


def usage_summary(db: Session, user: User) -> dict:
    """Current usage against limits, for the frontend and /payments/usage."""
    quizzes_today = quizzes_started_today(db, user.id)
    docs = documents_count(db, user.id)
    if not settings.enforce_free_tier:
        # Launch mode: everyone has full access, no limits reported
        return {
            "plan": "premium" if user.is_premium else "free",
            "is_premium": True,
            "quizzes_today": quizzes_today,
            "quiz_daily_limit": None,
            "documents_count": docs,
            "document_limit": None,
            "quiz_remaining_today": None,
            "uploads_remaining": None,
        }
    if user.is_premium:
        return {
            "plan": "premium",
            "is_premium": True,
            "quizzes_today": quizzes_today,
            "quiz_daily_limit": None,
            "documents_count": docs,
            "document_limit": None,
            "quiz_remaining_today": None,
            "uploads_remaining": None,
        }
    return {
        "plan": "free",
        "is_premium": False,
        "quizzes_today": quizzes_today,
        "quiz_daily_limit": FREE_QUIZ_SESSIONS_PER_DAY,
        "documents_count": docs,
        "document_limit": FREE_DOCUMENT_LIMIT,
        "quiz_remaining_today": max(0, FREE_QUIZ_SESSIONS_PER_DAY - quizzes_today),
        "uploads_remaining": max(0, FREE_DOCUMENT_LIMIT - docs),
    }
