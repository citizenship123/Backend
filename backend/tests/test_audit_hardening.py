"""
Regression tests for the October 2026 security/resilience audit.

Each test pins one fix so it cannot silently regress.
"""

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.ai import client as ai_client
from app.config import settings
from app.database import get_db
from app.models.document import Document, DocumentStatus
from app.models.quiz import QuizAttempt
from app.models.telegram import TelegramUser
from app.models.user import User
from app.models.workspace import WorkspaceRole, WorkspaceVisibility
from app.routes import auth as auth_routes
from app.routes.documents import get_document_file
from app.services import link_codes
from app.services import workspace as workspace_module
from app.services.auth import AuthService
from app.services.document import _bounded_filename
from app.services.quiz import QuizService
from app.services.telegram_bot import is_placeholder_account, telegram_bot
from app.services.workspace import WorkspaceService


def _make_user(db_session, email: str) -> User:
    user = User(email=email, hashed_password="x", full_name=email.split("@")[0])
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


# === Telegram: unlinking must revoke data access ===


def test_unlink_detaches_telegram_account_from_real_user(db_session, test_user):
    telegram_user = TelegramUser(
        user_id=test_user.id, telegram_id="555", language_code="en", is_active=True
    )
    db_session.add(telegram_user)
    db_session.commit()
    db_session.refresh(telegram_user)
    assert telegram_bot.has_data_access(telegram_user)

    telegram_bot.unlink(telegram_user, db_session)
    db_session.refresh(telegram_user)

    assert telegram_user.user_id != test_user.id
    assert is_placeholder_account(telegram_user.user)
    assert telegram_user.is_active is False
    assert not telegram_bot.has_data_access(telegram_user)


def test_unlink_reuses_the_existing_placeholder(db_session, test_user):
    placeholder = _make_user(db_session, "telegram_556@placeholder.ilm-ai.com")
    telegram_user = TelegramUser(user_id=test_user.id, telegram_id="556", language_code="en")
    db_session.add(telegram_user)
    db_session.commit()

    telegram_bot.unlink(telegram_user, db_session)

    assert telegram_user.user_id == placeholder.id


def test_deactivated_account_loses_bot_data_access(db_session, test_user):
    telegram_user = TelegramUser(
        user_id=test_user.id, telegram_id="557", language_code="en", is_active=True
    )
    db_session.add(telegram_user)
    test_user.is_active = False
    db_session.commit()
    db_session.refresh(telegram_user)

    assert not telegram_bot.has_data_access(telegram_user)


def test_redis_miss_is_an_invalid_code_not_an_outage(monkeypatch):
    class MissingKeyRedis:
        def getdel(self, _key):
            return None

    monkeypatch.setattr(settings, "redis_url", "redis://configured")
    monkeypatch.setattr(link_codes, "_get_redis", lambda: MissingKeyRedis())

    assert link_codes.consume_link_code("ABCDEFGH") is None


# === Workspaces: role hierarchy, join race and membership cap ===


@pytest.fixture
def workspace_with_two_admins(db_session, test_user):
    service = WorkspaceService(db_session)
    admin_a = _make_user(db_session, "admin-a@example.com")
    admin_b = _make_user(db_session, "admin-b@example.com")
    workspace = service.create(
        user=test_user,
        name="Study group",
        description=None,
        subject=None,
        visibility=WorkspaceVisibility.PUBLIC,
    )
    for admin in (admin_a, admin_b):
        service.join_public(admin, workspace.id)
        service.set_member_role(workspace.id, admin.id, WorkspaceRole.ADMIN)
    return service, workspace, admin_a, admin_b


def test_admin_cannot_demote_or_remove_another_admin(workspace_with_two_admins):
    service, workspace, admin_a, admin_b = workspace_with_two_admins
    actor = service.require_manager(workspace.id, admin_a.id)

    with pytest.raises(HTTPException) as demote:
        service.set_member_role(workspace.id, admin_b.id, WorkspaceRole.MEMBER, actor=actor)
    with pytest.raises(HTTPException) as remove:
        service.remove_member(workspace.id, admin_b.id, actor=actor)

    assert demote.value.status_code == remove.value.status_code == 403
    assert service.get_membership(workspace.id, admin_b.id).role == WorkspaceRole.ADMIN


def test_owner_can_demote_and_remove_an_admin(workspace_with_two_admins, test_user):
    service, workspace, _admin_a, admin_b = workspace_with_two_admins
    owner = service.require_owner(workspace.id, test_user.id)

    service.set_member_role(workspace.id, admin_b.id, WorkspaceRole.MEMBER, actor=owner)
    assert service.get_membership(workspace.id, admin_b.id).role == WorkspaceRole.MEMBER
    service.remove_member(workspace.id, admin_b.id, actor=owner)
    assert service.get_membership(workspace.id, admin_b.id) is None


def test_admin_can_still_manage_plain_members(workspace_with_two_admins, db_session):
    service, workspace, admin_a, _admin_b = workspace_with_two_admins
    member = _make_user(db_session, "member@example.com")
    service.join_public(member, workspace.id)
    actor = service.require_manager(workspace.id, admin_a.id)

    service.set_member_role(workspace.id, member.id, WorkspaceRole.ADMIN, actor=actor)
    assert service.get_membership(workspace.id, member.id).role == WorkspaceRole.ADMIN


def test_joining_respects_the_membership_cap(db_session, test_user, monkeypatch):
    service = WorkspaceService(db_session)
    joiner = _make_user(db_session, "joiner@example.com")
    first = service.create(
        user=test_user,
        name="One",
        description=None,
        subject=None,
        visibility=WorkspaceVisibility.PUBLIC,
    )
    second = service.create(
        user=test_user,
        name="Two",
        description=None,
        subject=None,
        visibility=WorkspaceVisibility.PUBLIC,
    )
    monkeypatch.setattr(workspace_module, "MAX_WORKSPACES_PER_USER", 1)

    service.join_public(joiner, first.id)
    with pytest.raises(HTTPException) as capped:
        service.join_public(joiner, second.id)
    assert capped.value.status_code == 400
    # Re-joining a workspace you are already in stays a no-op, even at the cap.
    service.join_public(joiner, first.id)


def test_concurrent_join_is_treated_as_already_joined(db_session, test_user, monkeypatch):
    service = WorkspaceService(db_session)
    joiner = _make_user(db_session, "racer@example.com")
    workspace = service.create(
        user=test_user,
        name="Race",
        description=None,
        subject=None,
        visibility=WorkspaceVisibility.PUBLIC,
    )
    real_commit = db_session.commit
    calls = {"n": 0}

    def commit_losing_the_race():
        calls["n"] += 1
        if calls["n"] == 1:
            raise IntegrityError("INSERT", {}, Exception("uq_workspace_member"))
        real_commit()

    monkeypatch.setattr(db_session, "rollback", lambda: None)
    monkeypatch.setattr(db_session, "commit", commit_losing_the_race)
    assert service.join_public(joiner, workspace.id).id == workspace.id


# === Quizzes: no deleting classmates' results, no sourceless access ===


def test_quiz_with_others_attempts_cannot_be_deleted(
    db_session, test_user, test_quiz, embedding_service_mock
):
    classmate = _make_user(db_session, "classmate@example.com")
    db_session.add(QuizAttempt(user_id=classmate.id, quiz_id=test_quiz.id, status="completed"))
    db_session.commit()

    with pytest.raises(HTTPException) as refused:
        QuizService(db_session, embedding_service_mock).delete_quiz(test_quiz.id, test_user.id)
    assert refused.value.status_code == 403


def test_quiz_needs_every_source_document_to_be_deleted(
    db_session, test_user, test_quiz, embedding_service_mock
):
    stranger = _make_user(db_session, "stranger@example.com")
    foreign = Document(
        user_id=stranger.id,
        original_filename="theirs.pdf",
        file_type="pdf",
        file_size=1,
        storage_path="/x.pdf",
        status=DocumentStatus.COMPLETED,
    )
    db_session.add(foreign)
    db_session.commit()
    test_quiz.document_ids = f"{test_quiz.document_ids},{foreign.id}"
    db_session.commit()

    with pytest.raises(HTTPException) as refused:
        QuizService(db_session, embedding_service_mock).delete_quiz(test_quiz.id, test_user.id)
    assert refused.value.status_code == 403


def test_owner_can_delete_unattempted_quiz(
    db_session, test_user, test_quiz, embedding_service_mock
):
    assert (
        QuizService(db_session, embedding_service_mock).delete_quiz(test_quiz.id, test_user.id)
        is True
    )


def test_quiz_without_sources_cannot_be_started(
    db_session, test_user, test_quiz, embedding_service_mock
):
    test_quiz.document_ids = None
    db_session.commit()

    with pytest.raises(HTTPException) as refused:
        QuizService(db_session, embedding_service_mock).start_attempt(test_user.id, test_quiz.id)
    assert refused.value.status_code == 403


# === Documents: bounded metadata and safe file serving ===


def test_long_filenames_are_truncated_keeping_the_extension():
    name = _bounded_filename("a" * 400 + ".pdf")
    assert len(name) == 255
    assert name.endswith(".pdf")


def test_client_paths_are_stripped_from_filenames():
    assert _bounded_filename("..\\..\\windows\\notes.txt") == "notes.txt"
    assert _bounded_filename("../../etc/passwd.md") == "passwd.md"


def test_text_files_are_served_with_nosniff_and_sandbox(db_session, test_user, tmp_path):
    path = tmp_path / "evil.txt"
    path.write_text("<script>alert(1)</script>")
    document = Document(
        user_id=test_user.id,
        original_filename="evil.txt",
        file_type="txt",
        file_size=path.stat().st_size,
        mime_type="text/plain",
        storage_path=str(path),
        status=DocumentStatus.COMPLETED,
    )
    db_session.add(document)
    db_session.commit()

    class Service:
        def get_readable_document(self, document_id, user_id):
            return db_session.get(Document, document_id)

    response = get_document_file(document.id, test_user, Service())

    assert response.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in response.headers["content-security-policy"]


def test_document_metadata_update_is_length_limited():
    from app.routes.documents import DocumentUpdateRequest

    with pytest.raises(ValueError):
        DocumentUpdateRequest(title="x" * 256)


# === Auth: throttled password endpoints and Google sign-up race ===


def test_change_password_is_rate_limited(db_session):
    app = FastAPI()
    app.include_router(auth_routes.router)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    auth_routes._auth_attempts.clear()
    body = {"current_password": "whatever1", "new_password": "whatever2"}
    try:
        statuses = [
            client.post("/auth/change-password", json=body).status_code
            for _ in range(auth_routes.AUTH_ATTEMPTS_PER_MINUTE + 1)
        ]
    finally:
        auth_routes._auth_attempts.clear()

    assert statuses[0] == 401
    assert statuses[-1] == 429


def test_google_signup_race_returns_conflict_not_500(db_session, monkeypatch):
    def lose_the_race():
        raise IntegrityError("INSERT", {}, Exception("users_email_key"))

    monkeypatch.setattr(db_session, "commit", lose_the_race)
    monkeypatch.setattr(db_session, "rollback", lambda: None)

    with pytest.raises(HTTPException) as conflict:
        AuthService(db_session).create_user_with_google(
            {"id": "google-1", "email": "new@gmail.com", "authoritative_email": True}
        )
    assert conflict.value.status_code == 409


# === Error responses never echo query strings ===


def test_not_found_response_omits_query_string():
    from main import app

    response = TestClient(app).get("/no-such-page?token=secret-reset-token")

    assert response.status_code == 404
    assert response.json()["path"] == "/no-such-page"
    assert "secret-reset-token" not in response.text


# === AI client: one bounded retry for transient provider failures ===


def _fake_post(responses):
    calls = []

    def post(self, url, **kwargs):
        calls.append(url)
        status, body, headers = responses[len(calls) - 1]
        return httpx.Response(
            status, json=body, headers=headers, request=httpx.Request("POST", url)
        )

    return post, calls


@pytest.fixture
def ai_key(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "sk-test-key")
    monkeypatch.setattr(ai_client.time, "sleep", lambda _s: None)


OK_BODY = {"choices": [{"message": {"content": "hello"}}], "usage": {"total_tokens": 3}}


def test_ai_client_retries_a_transient_503_once(monkeypatch, ai_key):
    post, calls = _fake_post([(503, {}, {"retry-after": "1"}), (200, OK_BODY, {})])
    monkeypatch.setattr(httpx.Client, "post", post)

    assert ai_client.chat_completion([{"role": "user", "content": "hi"}]) == "hello"
    assert len(calls) == 2


def test_ai_client_does_not_retry_client_errors(monkeypatch, ai_key):
    post, calls = _fake_post([(400, {}, {}), (200, OK_BODY, {})])
    monkeypatch.setattr(httpx.Client, "post", post)

    with pytest.raises(httpx.HTTPStatusError):
        ai_client.chat_completion([{"role": "user", "content": "hi"}])
    assert len(calls) == 1


def test_ai_client_gives_up_after_the_retry_budget(monkeypatch, ai_key):
    post, calls = _fake_post([(429, {}, {})] * ai_client._MAX_ATTEMPTS + [(200, OK_BODY, {})])
    monkeypatch.setattr(httpx.Client, "post", post)

    with pytest.raises(httpx.HTTPStatusError):
        ai_client.chat_completion([{"role": "user", "content": "hi"}])
    assert len(calls) == ai_client._MAX_ATTEMPTS


def test_retry_delay_is_capped():
    response = httpx.Response(
        429, headers={"retry-after": "3600"}, request=httpx.Request("POST", "https://x")
    )
    error = httpx.HTTPStatusError("busy", request=response.request, response=response)
    assert ai_client.retry_delay(error, 0) == ai_client._MAX_RETRY_DELAY_SECONDS
