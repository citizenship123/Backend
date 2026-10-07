"""
Regression tests for failure handling and trust-boundary checks.

Each test pins one rule that used to be enforced loosely or not at all:
rate limits, cross-site cookie use, quiz document scoping, grading when the
model is unavailable, reminder scheduling, and what a workspace member may see.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from starlette.requests import Request

from app.ai import AIClientError
from app.config import Settings, settings
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.learning import LearningGoal
from app.models.quiz import QuestionType, QuizAnswer, QuizDifficulty, QuizQuestion
from app.models.user import User
from app.models.workspace import WorkspaceVisibility
from app.routes.auth import reject_cross_site_origin, update_me
from app.routes.learning import update_learning_goal
from app.routes.workspaces import list_members
from app.schemas.auth import ProfileUpdate
from app.schemas.learning import LearningGoalUpdate
from app.services.quiz import QuizService
from app.services.rate_limit import SlidingWindowLimiter
from app.services.telegram_bot import (
    MAX_REMINDER_CATCH_UP_MINUTES,
    due_reminder_times,
    is_placeholder_account,
)
from app.services.workspace import WorkspaceService

# === Rate limiting ===


def test_limiter_blocks_only_the_key_that_exceeded_its_window():
    limiter = SlidingWindowLimiter(window_seconds=60)
    for _ in range(3):
        limiter.check("first", limit=3)

    with pytest.raises(HTTPException) as blocked:
        limiter.check("first", limit=3)
    assert blocked.value.status_code == 429
    assert int(blocked.value.headers["Retry-After"]) >= 1

    limiter.check("second", limit=3)  # another caller is unaffected

    limiter.clear()
    limiter.check("first", limit=3)


def test_limiter_evicts_the_least_recently_seen_key_when_full():
    limiter = SlidingWindowLimiter(max_keys=2)
    limiter.check("oldest", limit=1)
    limiter.check("middle", limit=1)
    limiter.check("newest", limit=1)  # evicts "oldest"

    limiter.check("oldest", limit=1)  # forgotten, so allowed again
    with pytest.raises(HTTPException):
        limiter.check("newest", limit=1)


# === Cross-site use of the refresh cookie ===


def _request_from(origin):
    headers = [(b"origin", origin.encode())] if origin else []
    return Request({"type": "http", "headers": headers})


def test_cookie_endpoints_refuse_other_sites(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "frontend_url", "https://app.example.com/")
    monkeypatch.setattr(settings, "cors_origins", "https://preview.example.com")

    reject_cross_site_origin(_request_from(None))  # native client: no Origin
    reject_cross_site_origin(_request_from("https://app.example.com"))
    reject_cross_site_origin(_request_from("https://preview.example.com"))

    for hostile in ("https://evil.example", "http://localhost:3000", "null"):
        with pytest.raises(HTTPException) as refused:
            reject_cross_site_origin(_request_from(hostile))
        assert refused.value.status_code == 403


def test_local_origins_are_trusted_outside_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "development")
    reject_cross_site_origin(_request_from("http://localhost:3001"))
    with pytest.raises(HTTPException):
        reject_cross_site_origin(_request_from("http://localhost.evil.example"))


# === Configuration ===


def test_unknown_environment_name_stops_startup():
    config = {"database_url": "sqlite://", "secret_key": "s" * 32, "jwt_secret_key": "j" * 32}
    assert Settings(app_env=" Production ", **config).is_production
    with pytest.raises(ValidationError):
        Settings(app_env="prod", **config)


# === Profile updates ===


def test_profile_update_changes_only_the_fields_sent(db_session, test_user):
    test_user.preferred_language = "uz"
    db_session.commit()

    updated = update_me(ProfileUpdate(full_name="  New Name "), test_user, db_session)

    assert updated.full_name == "New Name"
    assert updated.preferred_language == "uz"


@pytest.mark.parametrize(
    "payload",
    [
        {"avatar_url": "javascript:alert(1)"},
        {"preferred_language": "fr"},
        {"full_name": "x" * 256},
        {"is_superuser": True},
    ],
)
def test_profile_update_rejects_invalid_input(payload):
    with pytest.raises(ValidationError):
        ProfileUpdate(**payload)


# === Learning goals ===


def test_goal_update_is_partial(db_session, test_user):
    goal = LearningGoal(user_id=test_user.id, title="Pass the exam", description="Chapter 1")
    db_session.add(goal)
    db_session.commit()
    db_session.refresh(goal)

    updated = update_learning_goal(
        goal.id, LearningGoalUpdate(is_active=False), test_user, db_session
    )

    assert updated.is_active is False
    assert updated.title == "Pass the exam"
    assert updated.description == "Chapter 1"


# === Quiz generation: document scoping ===


def _document_with_chunk(db, owner_id, content):
    document = Document(
        user_id=owner_id,
        original_filename="notes.pdf",
        stored_filename="notes.pdf",
        file_type="pdf",
        file_size=10,
        title="Notes",
        status=DocumentStatus.COMPLETED,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    db.add(DocumentChunk(document_id=document.id, chunk_index=0, content=content))
    db.commit()
    return document


def _quiz_service(db, retrieval_results):
    retrieval = MagicMock()
    retrieval.retrieve.return_value = (retrieval_results, None)
    return QuizService(db=db, embedding_service=MagicMock(), retrieval_service=retrieval)


@pytest.fixture
def stranger(db_session):
    user = User(email="stranger@example.com", hashed_password="x", full_name="Stranger")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_quiz_never_reads_or_records_a_document_the_caller_cannot_read(
    db_session, test_user, test_document, stranger
):
    private = _document_with_chunk(db_session, stranger.id, "The stranger's private notes.")
    service = _quiz_service(db_session, retrieval_results=[])

    quiz = service.generate_quiz(
        user_id=test_user.id,
        document_ids=[test_document.id, private.id],
        num_questions=2,
    )

    assert quiz.document_ids == str(test_document.id)
    source_texts = " ".join(question.source_text or "" for question in quiz.questions)
    assert "private notes" not in source_texts
    # The creator must be able to start the quiz they just generated.
    assert service.start_attempt(test_user.id, quiz.id).status == "in_progress"


def test_quiz_uses_document_order_when_semantic_retrieval_is_empty(
    db_session, test_user, test_document
):
    service = _quiz_service(db_session, retrieval_results=[])

    chunks = service._retrieve_chunks_for_quiz(
        user_id=test_user.id,
        document_ids=[test_document.id],
        topic=None,
        language="en",
        num_chunks=5,
    )

    assert [chunk["content"] for chunk in chunks] == [
        "Machine learning is a subset of artificial intelligence.",
        "Supervised learning uses labeled datasets.",
    ]
    assert {chunk["document_title"] for chunk in chunks} == {"Test Document"}


def test_quiz_reports_nothing_found_when_a_requested_topic_has_no_match(
    db_session, test_user, test_document
):
    service = _quiz_service(db_session, retrieval_results=[])

    chunks = service._retrieve_chunks_for_quiz(
        user_id=test_user.id,
        document_ids=[test_document.id],
        topic="quantum chromodynamics",
        language="en",
        num_chunks=5,
    )

    assert chunks == []


def test_retrieval_errors_are_not_swallowed(db_session, test_user, test_document):
    service = _quiz_service(db_session, retrieval_results=[])
    service.retrieval_service.retrieve.side_effect = RuntimeError("index unavailable")

    with pytest.raises(RuntimeError):
        service._retrieve_chunks_for_quiz(
            user_id=test_user.id,
            document_ids=[test_document.id],
            topic=None,
            language="en",
            num_chunks=5,
        )


def test_generation_failure_does_not_expose_provider_details(
    db_session, test_user, test_document, monkeypatch
):
    def fail(*_args, **_kwargs):
        raise AIClientError("upstream said: quota exceeded for key AIza-secret")

    monkeypatch.setattr("app.services.quiz.chat_completion", fail)
    service = _quiz_service(db_session, retrieval_results=[])

    with pytest.raises(HTTPException) as failure:
        service._generate_questions_with_ai(
            chunks=[{"chunk_id": 1, "document_id": test_document.id, "content": "text"}],
            documents=[test_document],
            num_questions=1,
            difficulty=QuizDifficulty.EASY,
            question_types=[QuestionType.MCQ],
            topic=None,
            language="en",
            adaptive=False,
            context=MagicMock(),
        )

    assert failure.value.status_code == 502
    assert "AIza" not in failure.value.detail


# === Short-answer grading ===


def _short_answer_question(expected="Mitochondria produce ATP"):
    return SimpleNamespace(id=1, question_text="What do mitochondria do?", correct_answer=expected)


@pytest.mark.parametrize(
    "learner_answer, expected_correct",
    [
        ("a", False),  # a fragment of the expected answer is not an answer
        ("ATP", False),
        ("  mitochondria   PRODUCE atp ", True),
    ],
)
def test_grading_without_the_model_accepts_only_an_exact_match(
    db_session, monkeypatch, learner_answer, expected_correct
):
    def unavailable(*_args, **_kwargs):
        raise AIClientError("model unavailable")

    monkeypatch.setattr("app.services.quiz.chat_completion", unavailable)
    service = _quiz_service(db_session, retrieval_results=[])

    is_correct, feedback, confidence = service._evaluate_short_answer(
        _short_answer_question(), learner_answer
    )

    assert is_correct is expected_correct
    assert feedback is None
    assert confidence is None


@pytest.mark.parametrize(
    "model_reply",
    [
        '{"is_correct": "false", "feedback": "No."}',  # a truthy string, not a verdict
        '["not", "an", "object"]',
        "not json at all",
    ],
)
def test_malformed_grading_reply_is_not_trusted(db_session, monkeypatch, model_reply):
    monkeypatch.setattr("app.services.quiz.chat_completion", lambda *_a, **_k: model_reply)
    service = _quiz_service(db_session, retrieval_results=[])

    is_correct, _feedback, confidence = service._evaluate_short_answer(
        _short_answer_question(), "something unrelated"
    )

    assert is_correct is False
    assert confidence is None


def test_valid_grading_reply_is_used(db_session, monkeypatch):
    reply = '{"is_correct": true, "confidence": 0.9, "feedback": "Right."}'
    monkeypatch.setattr("app.services.quiz.chat_completion", lambda *_a, **_k: reply)
    service = _quiz_service(db_session, retrieval_results=[])

    assert service._evaluate_short_answer(_short_answer_question(), "They make ATP") == (
        True,
        "Right.",
        0.9,
    )


# === One answer per question ===


def test_database_refuses_a_second_answer_to_the_same_question(db_session, test_attempt):
    question = db_session.query(QuizQuestion).filter_by(quiz_id=test_attempt.quiz_id).first()
    db_session.add(QuizAnswer(attempt_id=test_attempt.id, question_id=question.id, answer_text="A"))
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                QuizAnswer(attempt_id=test_attempt.id, question_id=question.id, answer_text="B")
            )
            db_session.flush()


# === Telegram reminders ===


def _utc(hour, minute, second=0):
    return datetime(2026, 1, 1, hour, minute, second, tzinfo=timezone.utc)


def test_reminder_minutes_skipped_by_a_slow_tick_are_still_sent():
    # The previous tick handled 08:59; this one woke late, during 09:02.
    assert due_reminder_times(_utc(8, 59), _utc(9, 2, 30)) == ["09:00", "09:01", "09:02"]


def test_a_minute_is_never_sent_twice():
    assert due_reminder_times(_utc(9, 0), _utc(9, 0, 59)) == []


def test_reminder_catch_up_is_bounded_after_a_long_stall():
    due = due_reminder_times(_utc(1, 0), _utc(9, 0))
    assert len(due) == MAX_REMINDER_CATCH_UP_MINUTES
    assert due[-1] == "09:00"


def test_reminder_minutes_wrap_past_midnight():
    last_sent = datetime(2026, 1, 1, 23, 59, tzinfo=timezone.utc)
    now = datetime(2026, 1, 2, 0, 1, tzinfo=timezone.utc)
    assert due_reminder_times(last_sent, now) == ["00:00", "00:01"]


def test_only_the_reserved_domain_marks_a_placeholder_account():
    assert is_placeholder_account(User(email="telegram_42@placeholder.ilm-ai.com"))
    assert not is_placeholder_account(User(email="placeholder@gmail.com"))
    assert not is_placeholder_account(User(email="me@placeholder.ilm-ai.com.evil.example"))


# === Workspace member privacy ===


@pytest.mark.asyncio
async def test_member_emails_are_visible_only_to_managers_and_their_owner(db_session, test_user):
    joiner = User(email="joiner@example.com", hashed_password="x", full_name="Joiner")
    db_session.add(joiner)
    db_session.commit()
    db_session.refresh(joiner)

    service = WorkspaceService(db_session)
    workspace = service.create(
        user=test_user,
        name="Open study group",
        description=None,
        subject=None,
        visibility=WorkspaceVisibility.PUBLIC,
    )
    service.join_public(joiner, workspace.id)

    seen_by_joiner = {m.user_id: m.email for m in await list_members(workspace.id, joiner, service)}
    assert seen_by_joiner == {test_user.id: None, joiner.id: "joiner@example.com"}

    seen_by_owner = {
        m.user_id: m.email for m in await list_members(workspace.id, test_user, service)
    }
    assert seen_by_owner == {test_user.id: test_user.email, joiner.id: "joiner@example.com"}


# === Quiz attempt endpoints keep their documented shape ===


def test_attempt_endpoints_return_their_declared_shapes(db_session, test_user, test_quiz):
    from fastapi.testclient import TestClient

    from app.database import get_db
    from app.services.auth import get_current_user_required
    from app.services.rate_limit import ai_request_limiter
    from main import app

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user_required] = lambda: test_user
    ai_request_limiter.clear()
    try:
        client = TestClient(app)
        started = client.post(f"/api/v1/quizzes/{test_quiz.id}/attempts")
        assert started.status_code == 200
        assert set(started.json()) == {
            "id",
            "user_id",
            "quiz_id",
            "status",
            "started_at",
            "time_limit_minutes",
        }
        attempt_id = started.json()["id"]
        first, second = (
            db_session.query(QuizQuestion).filter_by(quiz_id=test_quiz.id).order_by(QuizQuestion.id)
        )

        graded = client.post(
            f"/api/v1/quizzes/attempts/{attempt_id}/answers",
            json={"question_id": first.id, "answer": "A"},
        )
        assert graded.status_code == 200
        assert graded.json()["is_correct"] is True
        assert graded.json()["attempt_completed"] is False

        batch = client.post(
            f"/api/v1/quizzes/attempts/{attempt_id}/answers/batch",
            json={
                "answers": [
                    {"question_id": first.id, "answer": "B"},  # already answered
                    {"question_id": second.id, "answer": "A"},
                ]
            },
        )
        assert batch.status_code == 200
        repeated, fresh = batch.json()["results"]
        assert repeated == {"question_id": first.id, "error": "Question already answered"}
        assert fresh["is_correct"] is True and "error" not in fresh
        assert batch.json()["attempt"]["score"] == 100.0

        review = client.get(f"/api/v1/quizzes/attempts/{attempt_id}")
        assert review.status_code == 200
        assert review.json()["attempt"]["status"] == "completed"
        assert [q["user_answer"] for q in review.json()["questions"]] == ["A", "A"]
    finally:
        app.dependency_overrides.clear()
        ai_request_limiter.clear()


# === Account settings ===


def test_profile_reports_whether_the_account_has_a_password(db_session, test_user):
    from app.schemas.auth import UserResponse

    google_only = User(email="google@example.com", google_id="g-1", full_name="Google User")
    db_session.add(google_only)
    db_session.commit()
    db_session.refresh(google_only)

    assert UserResponse.model_validate(test_user).has_password is True
    assert UserResponse.model_validate(google_only).has_password is False


def test_settings_can_change_name_and_language_over_http(db_session, test_user):
    from fastapi.testclient import TestClient

    from app.database import get_db
    from app.services.auth import get_current_user_required
    from main import app

    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_current_user_required] = lambda: test_user
    try:
        client = TestClient(app)
        updated = client.put(
            "/api/v1/auth/me", json={"full_name": "Renamed", "preferred_language": "uz"}
        )
        assert updated.status_code == 200
        assert updated.json()["full_name"] == "Renamed"
        assert updated.json()["preferred_language"] == "uz"
        assert updated.json()["has_password"] is True
        assert "hashed_password" not in updated.json()
        assert client.put("/api/v1/auth/me", json={"preferred_language": "de"}).status_code == 422
    finally:
        app.dependency_overrides.clear()


# === Short documents ===


def test_a_document_shorter_than_one_chunk_is_still_searchable():
    from app.services.chunking import chunking_service

    chunks = chunking_service.chunk_document("# Handout\nMitosis notes for the group.")
    assert [chunk.content for chunk in chunks] == ["# Handout\nMitosis notes for the group."]
    assert chunks[0].token_count > 0
    assert chunking_service.chunk_document("   \n ") == []
