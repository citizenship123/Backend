"""Regression tests for authentication security boundaries."""

from app.services.auth import AuthService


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
