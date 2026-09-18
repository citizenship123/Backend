"""Password recovery and Google account linking security checks."""

import pytest
from fastapi import HTTPException

from app.config import settings
from app.routes.auth import request_password_reset
from app.schemas.auth import PasswordResetRequest, UserLogin
from app.services.auth import AuthService


def test_reset_link_is_single_use_and_revokes_sessions(db_session, test_user):
    service = AuthService(db_session)
    test_user.hashed_password = service.hash_password("old-password")
    db_session.commit()
    old_access = service.create_access_token({"sub": test_user.uuid, "v": 0})
    old_refresh = service.create_refresh_token({"sub": test_user.uuid, "v": 0})

    reset_token = service.prepare_password_reset("TEST@example.com")
    assert reset_token
    assert service.prepare_password_reset("test@example.com") is None
    assert service.decode_token(reset_token) is None

    service.reset_password(reset_token, "new-password")
    assert service.authenticate_user("test@example.com", "new-password") == test_user
    assert service.authenticate_user("test@example.com", "old-password") is None
    assert service.get_current_user(old_access) is None
    with pytest.raises(HTTPException):
        service.reset_password(reset_token, "another-password")

    from fastapi import Response

    from app.routes.auth import refresh_token

    with pytest.raises(HTTPException) as exc:
        refresh_token(Response(), req={"refresh_token": old_refresh}, auth_service=service)
    assert exc.value.status_code == 401
    new_login = service.login_user(UserLogin(email="test@example.com", password="new-password"))
    assert service.get_current_user(new_login["access_token"]) == test_user


def test_google_cannot_take_over_non_authoritative_email(db_session, test_user):
    service = AuthService(db_session)
    data = {"id": "google-123", "email": test_user.email, "name": "Test"}
    with pytest.raises(HTTPException) as exc:
        service.create_user_with_google({**data, "authoritative_email": False})
    assert exc.value.status_code == 409
    assert test_user.google_id is None

    linked = service.create_user_with_google({**data, "authoritative_email": True})
    assert linked.id == test_user.id
    assert linked.google_id == "google-123"
    linked.is_active = False
    db_session.commit()
    with pytest.raises(HTTPException) as exc:
        service.create_user_with_google({**data, "authoritative_email": True})
    assert exc.value.status_code == 403


def test_reset_request_uses_email_provider_without_account_disclosure(
    db_session, test_user, monkeypatch
):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "resend_api_key", "test-key")
    monkeypatch.setattr(settings, "email_from", "Ilm AI <reset@example.com>")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")
    sent = []

    class Accepted:
        def raise_for_status(self):
            return None

    def fake_post(url, *, headers, json, timeout):
        sent.append((url, headers, json, timeout))
        return Accepted()

    monkeypatch.setattr("app.routes.auth.httpx.post", fake_post)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert len(sent) == 1
    assert sent[0][0] == "https://api.resend.com/emails"
    assert "https://example.com/reset-password?token=" in sent[0][2]["text"]
