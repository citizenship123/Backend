"""Regression tests for authentication security boundaries."""

from datetime import timedelta

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient

from app.config import Settings, settings
from app.database import get_db
from app.routes.auth import _auth_attempts, logout, refresh_token
from app.routes.quiz import BatchAnswerRequest
from app.schemas.auth import (
    ChangePassword,
    PasswordResetConfirm,
    RefreshRequest,
    TokenResponse,
    UserCreate,
)
from app.schemas.quiz import QuizResponse
from app.services.auth import AuthService, get_auth_service


def test_access_token_cannot_be_used_as_refresh_token(db_session, test_user):
    service = AuthService(db_session)
    access_token = service.create_access_token({"sub": test_user.uuid})

    assert service.decode_token(access_token, expected_type="refresh") is None


def test_refresh_token_has_explicit_type(db_session, test_user):
    service = AuthService(db_session)
    refresh_token = service.create_refresh_token({"sub": test_user.uuid})

    token_data = service.decode_token(refresh_token, expected_type="refresh")
    assert token_data is not None
    assert token_data.user_id == test_user.uuid
    assert service.decode_token(refresh_token) is None


def test_refresh_token_is_not_serialized_to_javascript(test_user):
    payload = TokenResponse.model_validate(
        {
            "access_token": "access",
            "refresh_token": "secret-refresh",
            "user": test_user,
        }
    )
    assert "refresh_token" not in payload.model_dump()


def test_mobile_tokens_refresh_and_browser_cannot_read_them(db_session, test_user):
    from main import app

    service = AuthService(db_session)
    test_user.hashed_password = service.hash_password("mobile-password")
    db_session.commit()
    app.dependency_overrides[get_auth_service] = lambda: service
    _auth_attempts.clear()
    try:
        client = TestClient(app)
        path = "/api/v1/auth/mobile/login"
        credentials = {"email": test_user.email, "password": "mobile-password"}
        assert (
            client.post(
                path, json=credentials, headers={"Origin": "https://example.com"}
            ).status_code
            == 403
        )
        signed_in = client.post(path, json=credentials)
        assert signed_in.status_code == 200
        tokens = signed_in.json()
        assert tokens["access_token"] and tokens["refresh_token"]
        registered = client.post(
            "/api/v1/auth/mobile/register",
            json={"email": "new-mobile@example.com", "password": "mobile-password"},
        )
        assert registered.status_code == 201
        assert registered.json()["refresh_token"]
        rotated = client.post(
            "/api/v1/auth/mobile/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert rotated.status_code == 200
        assert rotated.json()["access_token"]
        assert (
            client.post(
                "/api/v1/auth/mobile/refresh", json={"refresh_token": tokens["refresh_token"]}
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/mobile/refresh",
                json={"refresh_token": tokens["refresh_token"]},
                headers={"Origin": "https://example.com"},
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.pop(get_auth_service, None)
        _auth_attempts.clear()


def test_quiz_questions_do_not_expose_answers(test_quiz):
    payload = QuizResponse.model_validate(test_quiz).model_dump()["questions"][0]
    assert "correct_answer" not in payload
    assert "explanation" not in payload
    assert "source_text" not in payload
    assert payload["is_true_false"] is False


@pytest.mark.parametrize(
    "schema,field,other",
    [
        (UserCreate, "password", {"email": "user@example.com"}),
        (PasswordResetConfirm, "new_password", {"token": "reset-token"}),
        (ChangePassword, "new_password", {"current_password": "old-password"}),
    ],
)
def test_new_password_cannot_be_silently_truncated(schema, field, other):
    with pytest.raises(ValueError):
        schema(**other, **{field: "🔒" * 19})  # 76 UTF-8 bytes


def test_existing_password_cannot_be_extended_past_bcrypt_limit(db_session):
    service = AuthService(db_session)
    hashed = service.hash_password("p" * 72)
    assert service.verify_password("p" * 72, hashed)
    assert not service.verify_password("p" * 72 + "extra", hashed)


def test_production_rejects_weak_signing_keys():
    config = {
        "_env_file": None,
        "app_env": "production",
        "database_url": "postgresql://unused:unused@localhost/unused",
        "jwt_secret_key": "j" * 32,
    }
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(secret_key="short", **config)
    assert Settings(secret_key="s" * 32, **config).is_production


def test_batch_answers_are_bounded_and_validated():
    with pytest.raises(ValueError):
        BatchAnswerRequest(answers=[{"question_id": 1, "answer": "x" * 501}])
    with pytest.raises(ValueError):
        BatchAnswerRequest(answers=[{"question_id": 1, "answer": "A"}] * 21)


def test_login_attempts_ignore_spoofed_forwarded_client(monkeypatch):
    from main import app

    class InvalidLogin:
        def login_user(self, _data):
            raise HTTPException(status_code=401, detail="Invalid credentials")

    _auth_attempts.clear()
    monkeypatch.setattr(settings, "app_env", "production")
    app.dependency_overrides[get_auth_service] = lambda: InvalidLogin()
    try:
        client = TestClient(app)
        payload = {"email": "nobody@example.com", "password": "wrong-password"}
        first_client = {"X-Forwarded-For": "198.51.100.1"}
        for _ in range(20):
            assert (
                client.post("/api/v1/auth/login", json=payload, headers=first_client).status_code
                == 401
            )
        response = client.post("/api/v1/auth/login", json=payload, headers=first_client)
        assert response.status_code == 429
        assert int(response.headers["Retry-After"]) > 0
        assert (
            client.post(
                "/api/v1/auth/login", json=payload, headers={"X-Forwarded-For": "198.51.100.2"}
            ).status_code
            == 429
        )
    finally:
        app.dependency_overrides.pop(get_auth_service, None)
        _auth_attempts.clear()


def test_refresh_is_one_use_and_logout_revokes_all_sessions(db_session, test_user):
    service = AuthService(db_session)
    claims = {"sub": test_user.uuid, "v": test_user.auth_version}
    first_access = service.create_access_token(claims)
    first_refresh = service.create_refresh_token(claims)
    another_refresh = service.create_refresh_token(claims)

    rotated = refresh_token(
        Response(), req=RefreshRequest(refresh_token=first_refresh), auth_service=service
    )
    with pytest.raises(HTTPException) as replay:
        refresh_token(
            Response(), req=RefreshRequest(refresh_token=first_refresh), auth_service=service
        )
    assert replay.value.status_code == 401

    cookie_rotated = refresh_token(
        Response(), req=None, refresh_cookie=another_refresh, auth_service=service
    )

    # Native logout still revokes the session after its access token expires.
    logout(
        Response(),
        req=RefreshRequest(refresh_token=cookie_rotated["refresh_token"]),
        refresh_cookie=None,
        current_user=None,
        auth_service=service,
    )
    assert service.get_current_user(first_access) is None
    assert service.get_current_user(rotated["access_token"]) is None
    for token in (rotated["refresh_token"], cookie_rotated["refresh_token"]):
        with pytest.raises(HTTPException) as revoked:
            refresh_token(Response(), req=RefreshRequest(refresh_token=token), auth_service=service)
        assert revoked.value.status_code == 401


def test_logout_rejects_unregistered_refresh_token(db_session, test_user):
    service = AuthService(db_session)
    rogue = service.create_access_token(
        {"sub": test_user.uuid, "v": test_user.auth_version}, token_type="refresh"
    )
    with pytest.raises(HTTPException) as rejected:
        logout(
            Response(),
            req=RefreshRequest(refresh_token=rogue),
            refresh_cookie=None,
            current_user=None,
            auth_service=service,
        )
    assert rejected.value.status_code == 401


def test_logout_accepts_refresh_when_access_expired(db_session, test_user):
    from main import app

    service = AuthService(db_session)
    claims = {"sub": test_user.uuid, "v": test_user.auth_version}
    expired_access = service.create_access_token(claims, expires_delta=timedelta(seconds=-1))
    stored_refresh = service.create_refresh_token(claims)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_auth_service] = lambda: service
    try:
        response = TestClient(app).post(
            "/api/v1/auth/logout",
            json={"refresh_token": stored_refresh},
            headers={"Authorization": f"Bearer {expired_access}"},
        )
        assert response.status_code == 200
        assert service.get_user_for_refresh_token(stored_refresh) is None
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_auth_service, None)


def test_refresh_rejects_malformed_json_body():
    from main import app

    client = TestClient(app)
    assert client.post("/api/v1/auth/refresh", json=["invalid"]).status_code == 422
