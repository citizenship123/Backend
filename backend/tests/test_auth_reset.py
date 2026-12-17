"""Password recovery and Google account linking security checks."""

import base64
from email import policy
from email.parser import BytesParser

import httpx
import pytest
from fastapi import HTTPException

from app.config import settings
from app.routes.auth import request_password_reset
from app.schemas.auth import PasswordResetRequest, RefreshRequest, UserLogin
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
        refresh_token(
            Response(), req=RefreshRequest(refresh_token=old_refresh), auth_service=service
        )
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


def test_reset_request_uses_brevo_without_account_disclosure(db_session, test_user, monkeypatch):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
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
    assert sent[0][0] == "https://api.brevo.com/v3/smtp/email"
    assert sent[0][1]["api-key"] == "test-key"
    assert sent[0][2]["sender"] == {"name": "Ilm AI", "email": "reset@example.com"}
    assert sent[0][2]["to"] == [{"email": test_user.email}]
    assert "https://example.com/reset-password?token=" in sent[0][2]["textContent"]
    assert sent[0][3] == 10.0


def test_failed_reset_delivery_allows_retry_without_disclosing_account(
    db_session, test_user, monkeypatch
):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
    monkeypatch.setattr(settings, "email_from", "reset@example.com")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")

    def reject(*args, **kwargs):
        raise httpx.ConnectError("provider unavailable")

    monkeypatch.setattr("app.routes.auth.httpx.post", reject)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert test_user.password_reset_sent_at is None
    assert service.prepare_password_reset(test_user.email) is not None


def test_brevo_rejection_keeps_response_generic(db_session, test_user, monkeypatch):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
    monkeypatch.setattr(settings, "email_from", "reset@example.com")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")
    request = httpx.Request("POST", "https://api.brevo.com/v3/smtp/email")
    response = httpx.Response(403, request=request)

    def reject(*args, **kwargs):
        response.raise_for_status()

    monkeypatch.setattr("app.routes.auth.httpx.post", reject)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert test_user.password_reset_sent_at is None


def test_reset_refuses_unconfigured_or_invalid_sender(db_session, test_user, monkeypatch):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
    monkeypatch.setattr(settings, "email_from", "reset@example.com\r\nBcc: attacker@example.com")
    with pytest.raises(HTTPException) as invalid_sender:
        request_password_reset(PasswordResetRequest(email=test_user.email), service)
    assert invalid_sender.value.status_code == 503
    monkeypatch.setattr(settings, "email_from", "reset@example.com")
    monkeypatch.setattr(settings, "brevo_api_key", None)
    with pytest.raises(HTTPException) as missing_auth:
        request_password_reset(PasswordResetRequest(email=test_user.email), service)
    assert missing_auth.value.status_code == 503
    assert test_user.password_reset_sent_at is None


def test_gmail_api_sends_from_authorized_sender_without_account_disclosure(
    db_session, test_user, monkeypatch
):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "gmail")
    monkeypatch.setattr(settings, "email_from", "Ilm AI <sender@gmail.com>")
    monkeypatch.setattr(settings, "gmail_sender_email", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_oauth_client_id", "client-id")
    monkeypatch.setattr(settings, "gmail_oauth_client_secret", "client-secret")
    monkeypatch.setattr(settings, "gmail_oauth_refresh_token", "private-refresh")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")
    calls = []

    class Accepted:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        if url == "https://oauth2.googleapis.com/token":
            return Accepted({"access_token": "short-lived-access"})
        return Accepted({"id": "sent"})

    monkeypatch.setattr("app.routes.auth.httpx.post", fake_post)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert len(calls) == 2
    assert calls[0][1]["data"] == {
        "client_id": "client-id",
        "client_secret": "client-secret",
        "refresh_token": "private-refresh",
        "grant_type": "refresh_token",
    }
    assert calls[0][1]["timeout"] == 10.0
    assert calls[1][0] == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
    assert calls[1][1]["headers"] == {"Authorization": "Bearer short-lived-access"}
    assert calls[1][1]["timeout"] == 10.0
    raw = base64.urlsafe_b64decode(calls[1][1]["json"]["raw"])
    message = BytesParser(policy=policy.default).parsebytes(raw)
    assert message["From"] == "Ilm AI <sender@gmail.com>"
    assert message["To"] == test_user.email
    assert "https://example.com/reset-password?token=" in message.get_content()


def test_gmail_sender_mismatch_fails_before_account_lookup(db_session, test_user, monkeypatch):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "gmail")
    monkeypatch.setattr(settings, "email_from", "other@gmail.com")
    monkeypatch.setattr(settings, "gmail_sender_email", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_oauth_client_id", "client-id")
    monkeypatch.setattr(settings, "gmail_oauth_client_secret", "client-secret")
    monkeypatch.setattr(settings, "gmail_oauth_refresh_token", "private-refresh")
    with pytest.raises(HTTPException) as mismatch:
        request_password_reset(PasswordResetRequest(email=test_user.email), service)
    assert mismatch.value.status_code == 503
    assert test_user.password_reset_sent_at is None


def test_gmail_oauth_failure_allows_retry_without_leaking_token(
    db_session, test_user, monkeypatch, caplog
):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "gmail")
    monkeypatch.setattr(settings, "email_from", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_sender_email", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_oauth_client_id", "client-id")
    monkeypatch.setattr(settings, "gmail_oauth_client_secret", "client-secret")
    monkeypatch.setattr(settings, "gmail_oauth_refresh_token", "private-refresh")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")

    def reject(*args, **kwargs):
        raise httpx.ConnectError("provider rejected private-refresh")

    monkeypatch.setattr("app.routes.auth.httpx.post", reject)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert test_user.password_reset_sent_at is None
    assert "private-refresh" not in caplog.text


def test_gmail_send_failure_keeps_response_generic(db_session, test_user, monkeypatch):
    service = AuthService(db_session)
    monkeypatch.setattr(settings, "email_provider", "gmail")
    monkeypatch.setattr(settings, "email_from", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_sender_email", "sender@gmail.com")
    monkeypatch.setattr(settings, "gmail_oauth_client_id", "client-id")
    monkeypatch.setattr(settings, "gmail_oauth_client_secret", "client-secret")
    monkeypatch.setattr(settings, "gmail_oauth_refresh_token", "private-refresh")
    monkeypatch.setattr(settings, "frontend_url", "https://example.com")

    class AccessToken:
        def raise_for_status(self):
            pass

        def json(self):
            return {"access_token": "short-lived-access"}

    def fake_post(url, **kwargs):
        if url == "https://oauth2.googleapis.com/token":
            return AccessToken()
        raise httpx.ConnectError("Gmail send unavailable")

    monkeypatch.setattr("app.routes.auth.httpx.post", fake_post)
    known = request_password_reset(PasswordResetRequest(email=test_user.email), service)
    unknown = request_password_reset(PasswordResetRequest(email="missing@example.com"), service)
    assert known == unknown
    assert test_user.password_reset_sent_at is None
