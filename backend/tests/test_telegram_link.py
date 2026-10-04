"""
Tests for Telegram account linking: link codes and bot-side redemption.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI, HTTPException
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

    def test_configured_redis_outage_never_falls_back_to_memory(self, monkeypatch):
        monkeypatch.setattr(settings, "redis_url", "redis://unavailable")
        monkeypatch.setattr(link_codes, "_get_redis", lambda: None)
        with pytest.raises(HTTPException) as issue:
            link_codes.create_link_code(user_id=42)
        with pytest.raises(HTTPException) as redeem:
            link_codes.consume_link_code("ABCDEFGH")
        assert issue.value.status_code == redeem.value.status_code == 503
        assert not link_codes._memory_store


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


def test_bot_reports_link_storage_outage(monkeypatch):
    database = MagicMock()
    monkeypatch.setattr(telegram_bot, "get_db", lambda: database)
    monkeypatch.setattr(
        telegram_bot,
        "get_or_create_telegram_user",
        lambda **_kwargs: SimpleNamespace(language_code="en"),
    )

    def unavailable(*_args):
        raise HTTPException(503, "Unavailable")

    monkeypatch.setattr(telegram_bot, "try_link_with_code", unavailable)
    reply = AsyncMock()
    update = SimpleNamespace(
        effective_user=SimpleNamespace(
            id=1, username=None, first_name=None, last_name=None, language_code="en"
        ),
        message=SimpleNamespace(reply_text=reply),
    )
    asyncio.run(telegram_bot.cmd_start(update, SimpleNamespace(args=["ABCDEFGH"])))
    assert "temporarily unavailable" in reply.await_args.args[0]
    database.close.assert_called_once()
