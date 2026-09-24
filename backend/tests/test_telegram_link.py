"""
Tests for Telegram account linking: link codes and bot-side redemption.
"""

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.models.telegram import TelegramUser
from app.routes.telegram import router as telegram_router
from app.services import link_codes
from app.services.telegram_bot import telegram_bot

_REAL_CLIENT_SEND = httpx.Client.send


def test_webhook_requires_telegram_secret(monkeypatch):
    monkeypatch.setattr(httpx.Client, "send", _REAL_CLIENT_SEND)
    monkeypatch.setattr(settings, "telegram_bot_token", "test-bot-token")
    processed = []

    async def process(update):
        processed.append(update)

    monkeypatch.setattr(telegram_bot, "process_update", process)
    app = FastAPI()
    app.include_router(telegram_router)
    client = TestClient(app)

    assert client.post("/telegram/webhook", json={"update_id": 1}).status_code == 403
    assert (
        client.post(
            "/telegram/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
        ).status_code
        == 403
    )
    assert processed == []
    assert (
        client.post(
            "/telegram/webhook",
            json=[{"update_id": 1}],
            headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
        ).status_code
        == 400
    )
    response = client.post(
        "/telegram/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
    )
    assert response.status_code == 200
    assert processed == [{"update_id": 1}]
    assert client.post("/telegram/link", json={}).status_code == 404


class TestLinkCodes:
    """Tests for the link code store (in-memory fallback path)."""

    def setup_method(self):
        # Force the in-memory store so tests don't depend on a live Redis
        link_codes._redis_checked = True
        link_codes._redis_client = None
        link_codes._memory_store.clear()

    def test_create_and_consume_roundtrip(self):
        code = link_codes.create_link_code(user_id=42)

        assert len(code) == 8
        assert link_codes.consume_link_code(code) == 42

    def test_code_is_single_use(self):
        code = link_codes.create_link_code(user_id=42)

        assert link_codes.consume_link_code(code) == 42
        assert link_codes.consume_link_code(code) is None

    def test_invalid_code_returns_none(self):
        assert link_codes.consume_link_code("NOTACODE") is None
        assert link_codes.consume_link_code("") is None

    def test_code_is_case_insensitive_on_consume(self):
        code = link_codes.create_link_code(user_id=7)

        assert link_codes.consume_link_code(code.lower()) == 7


class TestBotLinking:
    """Tests for bot-side link code redemption."""

    def setup_method(self):
        link_codes._redis_checked = True
        link_codes._redis_client = None
        link_codes._memory_store.clear()

    def test_try_link_with_valid_code(self, db_session, test_user):
        telegram_user = TelegramUser(
            user_id=test_user.id,
            telegram_id="123456",
            language_code="en",
            is_active=False,
        )
        db_session.add(telegram_user)
        db_session.commit()

        code = link_codes.create_link_code(user_id=test_user.id)
        linked = telegram_bot.try_link_with_code(telegram_user, code, db_session)

        assert linked is True
        assert telegram_user.user_id == test_user.id
        assert telegram_user.is_active is True

    def test_try_link_with_invalid_code(self, db_session, test_user):
        telegram_user = TelegramUser(
            user_id=test_user.id,
            telegram_id="123456",
            language_code="en",
        )
        db_session.add(telegram_user)
        db_session.commit()

        linked = telegram_bot.try_link_with_code(telegram_user, "BADCODE1", db_session)

        assert linked is False
