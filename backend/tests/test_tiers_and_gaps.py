"""
Tests for free-tier quota enforcement, quiz-driven knowledge gap detection,
and the payments read side.
"""

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.models.learning import KnowledgeGap
from app.models.quiz import (
    QuestionType,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
)
from app.models.user import User, UserRole
from app.services import tiers
from app.services.gap_detection import analyze_completed_attempt
from app.services.payment import PaymentService


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _make_quiz(db, topic="Photosynthesis"):
    quiz = Quiz(title=f"{topic} quiz", topic=topic, difficulty=QuizDifficulty.MEDIUM)
    db.add(quiz)
    db.flush()
    question = QuizQuestion(
        quiz_id=quiz.id,
        question_text="What produces oxygen?",
        question_type=QuestionType.MCQ,
        option_a="Plants",
        option_b="Rocks",
        correct_answer="A",
        source_page=3,
    )
    db.add(question)
    db.flush()
    return quiz, question


def _attempt(db, user_id, quiz, question, correct, completed=True):
    attempt = QuizAttempt(
        user_id=user_id,
        quiz_id=quiz.id,
        status="completed" if completed else "in_progress",
        started_at=_now(),
        completed_at=_now() if completed else None,
        score=100.0 if correct else 0.0,
    )
    db.add(attempt)
    db.flush()
    db.add(
        QuizAnswer(
            attempt_id=attempt.id,
            question_id=question.id,
            answer_text="A" if correct else "B",
            is_correct=correct,
            points_earned=1 if correct else 0,
        )
    )
    db.flush()
    return attempt


@pytest.fixture
def enforced_free_tier(monkeypatch):
    """Enable free-tier enforcement (off by default during launch)."""
    from app.config import settings

    monkeypatch.setattr(settings, "enforce_free_tier", True)


class TestLaunchMode:
    """While enforce_free_tier is False (default), everyone has full access."""

    def test_quota_not_enforced_by_default(self, db_session, test_user):
        quiz, question = _make_quiz(db_session)
        for _ in range(tiers.FREE_QUIZ_SESSIONS_PER_DAY + 3):
            _attempt(db_session, test_user.id, quiz, question, correct=True)
        tiers.enforce_quiz_quota(db_session, test_user)  # should not raise
        tiers.enforce_upload_quota(db_session, test_user)  # should not raise

    def test_usage_reports_unlimited_by_default(self, db_session, test_user):
        usage = tiers.usage_summary(db_session, test_user)
        assert usage["is_premium"] is True
        assert usage["quiz_daily_limit"] is None
        assert usage["document_limit"] is None


@pytest.mark.usefixtures("enforced_free_tier")
class TestFreeTierQuotas:
    def test_free_user_blocked_after_daily_quiz_limit(self, db_session, test_user):
        quiz, question = _make_quiz(db_session)
        for _ in range(tiers.FREE_QUIZ_SESSIONS_PER_DAY):
            _attempt(db_session, test_user.id, quiz, question, correct=True)

        with pytest.raises(HTTPException) as exc:
            tiers.enforce_quiz_quota(db_session, test_user)
        assert exc.value.status_code == 402

    def test_free_user_allowed_under_limit(self, db_session, test_user):
        quiz, question = _make_quiz(db_session)
        _attempt(db_session, test_user.id, quiz, question, correct=True)
        tiers.enforce_quiz_quota(db_session, test_user)  # should not raise

    def test_premium_user_unlimited(self, db_session, test_user):
        test_user.role = UserRole.PREMIUM
        quiz, question = _make_quiz(db_session)
        for _ in range(tiers.FREE_QUIZ_SESSIONS_PER_DAY + 2):
            _attempt(db_session, test_user.id, quiz, question, correct=True)
        tiers.enforce_quiz_quota(db_session, test_user)  # should not raise

    def test_upload_quota_counts_documents(self, db_session, test_user):
        from app.models.document import Document, DocumentStatus

        for i in range(tiers.FREE_DOCUMENT_LIMIT):
            db_session.add(
                Document(
                    user_id=test_user.id,
                    original_filename=f"doc{i}.pdf",
                    file_type="pdf",
                    file_size=100,
                    status=DocumentStatus.COMPLETED,
                )
            )
        db_session.flush()
        with pytest.raises(HTTPException) as exc:
            tiers.enforce_upload_quota(db_session, test_user)
        assert exc.value.status_code == 402

    def test_usage_summary_shapes(self, db_session, test_user):
        usage = tiers.usage_summary(db_session, test_user)
        assert usage["plan"] == "free"
        assert usage["quiz_daily_limit"] == tiers.FREE_QUIZ_SESSIONS_PER_DAY
        test_user.role = UserRole.PREMIUM
        usage = tiers.usage_summary(db_session, test_user)
        assert usage["plan"] == "premium"
        assert usage["quiz_daily_limit"] is None


class TestGapDetection:
    def test_struggling_topic_creates_gap(self, db_session, test_user):
        quiz, question = _make_quiz(db_session, topic="Cell Biology")
        attempt = _attempt(db_session, test_user.id, quiz, question, correct=False)

        analyze_completed_attempt(db_session, attempt)

        gap = (
            db_session.query(KnowledgeGap)
            .filter_by(user_id=test_user.id, topic="Cell Biology")
            .first()
        )
        assert gap is not None
        assert not gap.is_resolved
        assert gap.severity in ("medium", "high", "critical")
        assert "accuracy" in (gap.evidence or "")

    def test_mastery_resolves_existing_gap(self, db_session, test_user):
        quiz, question = _make_quiz(db_session, topic="Algebra")
        bad = _attempt(db_session, test_user.id, quiz, question, correct=False)
        analyze_completed_attempt(db_session, bad)

        # Now ace it repeatedly — overall accuracy crosses the resolve bar
        for _ in range(5):
            good = _attempt(db_session, test_user.id, quiz, question, correct=True)
        analyze_completed_attempt(db_session, good)

        gap = (
            db_session.query(KnowledgeGap).filter_by(user_id=test_user.id, topic="Algebra").first()
        )
        assert gap is not None
        assert gap.is_resolved

    def test_gap_updates_rather_than_duplicates(self, db_session, test_user):
        quiz, question = _make_quiz(db_session, topic="Chemistry")
        for _ in range(2):
            attempt = _attempt(db_session, test_user.id, quiz, question, correct=False)
            analyze_completed_attempt(db_session, attempt)

        gaps = (
            db_session.query(KnowledgeGap).filter_by(user_id=test_user.id, topic="Chemistry").all()
        )
        assert len(gaps) == 1


class TestPaymentsReadSide:
    def test_subscription_summary_default_free(self, db_session, test_user):
        summary = PaymentService(db_session).subscription_summary(test_user)
        assert summary["status"] == "inactive"
        assert summary["plan"] == "free"

    def test_get_or_create_subscription_idempotent(self, db_session, test_user):
        service = PaymentService(db_session)
        first = service.get_or_create_subscription(test_user)
        second = service.get_or_create_subscription(test_user)
        assert first.id == second.id

    def test_billing_history_empty(self, db_session, test_user):
        assert PaymentService(db_session).billing_history(test_user) == []

    def test_webhook_activation_promotes_role(self, db_session, test_user):
        service = PaymentService(db_session)
        sub = service.get_or_create_subscription(test_user)
        sub.stripe_customer_id = "cus_test123"
        db_session.flush()

        service._on_checkout_completed(
            {
                "client_reference_id": str(test_user.id),
                "customer": "cus_test123",
                "subscription": "sub_test123",
            }
        )
        db_session.refresh(test_user)
        assert test_user.role == UserRole.PREMIUM
        assert sub.status == "active"

    def test_subscription_deleted_demotes_role(self, db_session, test_user):
        service = PaymentService(db_session)
        sub = service.get_or_create_subscription(test_user)
        sub.stripe_customer_id = "cus_test456"
        test_user.role = UserRole.PREMIUM
        sub.status = "active"
        db_session.flush()

        service._on_subscription_deleted({"customer": "cus_test456"})
        db_session.refresh(test_user)
        assert test_user.role == UserRole.FREE
        assert sub.status == "canceled"
