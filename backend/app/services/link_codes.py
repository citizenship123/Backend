"""
Short-lived link codes for connecting Telegram accounts to Ilm AI accounts.

Codes live in-process only when Redis is not configured. A configured Redis
must be available so a code issued by one instance works on every replica.
"""

import logging
import secrets
import string
import time
from threading import Lock
from typing import Dict, Optional, Tuple

from fastapi import HTTPException

from ..config import settings

logger = logging.getLogger(__name__)

LINK_CODE_TTL_SECONDS = 300
_KEY_PREFIX = "telegram:link:"
_CODE_ALPHABET = string.ascii_uppercase + string.digits

_redis_client = None
_redis_checked = False

_memory_store: Dict[str, Tuple[int, float]] = {}  # code -> (user_id, expires_at)
_memory_lock = Lock()


def _get_redis():
    """Return the configured Redis client, retrying after connection failures."""
    global _redis_client, _redis_checked
    if _redis_checked and (_redis_client is not None or not settings.redis_url):
        return _redis_client
    if not settings.redis_url:
        _redis_checked = True
        return None
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
        client.ping()
        _redis_client = client
    except Exception:
        logger.exception("Redis unavailable for link codes")
        _redis_client = None
    _redis_checked = True
    return _redis_client


def _purge_expired_memory_codes() -> None:
    now = time.monotonic()
    expired = [code for code, (_uid, exp) in _memory_store.items() if exp < now]
    for code in expired:
        del _memory_store[code]


def create_link_code(user_id: int) -> str:
    """Generate and store a one-time link code for the given user."""
    code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))

    client = _get_redis()
    if client is not None:
        try:
            client.setex(f"{_KEY_PREFIX}{code}", LINK_CODE_TTL_SECONDS, str(user_id))
            return code
        except Exception:
            logger.exception("Redis write failed for link code")
            raise HTTPException(503, "Account linking is temporarily unavailable.")

    if settings.redis_url:
        raise HTTPException(503, "Account linking is temporarily unavailable.")

    with _memory_lock:
        _purge_expired_memory_codes()
        _memory_store[code] = (user_id, time.monotonic() + LINK_CODE_TTL_SECONDS)
    return code


def consume_link_code(code: str) -> Optional[int]:
    """Redeem a link code, returning the user_id it was issued for (once)."""
    code = code.strip().upper()
    if not code:
        return None

    client = _get_redis()
    if client is not None:
        try:
            value = client.getdel(f"{_KEY_PREFIX}{code}")
        except Exception:
            logger.exception("Redis read failed for link code")
            raise HTTPException(503, "Account linking is temporarily unavailable.")
        # A missing key is a wrong or expired code, not an outage.
        return int(value) if value is not None else None

    if settings.redis_url:
        raise HTTPException(503, "Account linking is temporarily unavailable.")

    with _memory_lock:
        _purge_expired_memory_codes()
        entry = _memory_store.pop(code, None)
    if entry:
        return entry[0]
    return None
