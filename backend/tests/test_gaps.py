"""Tests for quiz-driven knowledge gap detection."""

from datetime import datetime, timezone

from app.models.learning import KnowledgeGap
from app.models.quiz import (
    QuestionType,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
)
from app.routes.learning import router as learning_router
from app.services.gap_detection import analyze_completed_attempt


def test_resolve_gap_requires_post():
    route = next(
        route
        for route in learning_router.routes
        if route.path == "/learning/knowledge-gaps/{gap_id}/resolve"
    )
    assert route.methods == {"POST"}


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


def test_gap_for_a_quiz_without_a_topic_is_named_after_the_material():
    from app.services.gap_detection import gap_topic

    assert gap_topic(Quiz(title="Quiz: Biology notes", topic=None)) == "Biology notes"
    assert gap_topic(Quiz(title="Quiz: Biology notes", topic="Cells")) == "Cells"
    assert gap_topic(Quiz(title="Midterm", topic=None)) == "Midterm"
    assert gap_topic(Quiz(title="Quiz: ", topic=None)) == "General"
