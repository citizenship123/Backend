"""
Tests for Telegram account linking: link codes and bot-side redemption.
"""

from app.models.telegram import TelegramUser
from app.services import link_codes
from app.services.telegram_bot import telegram_bot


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
