"""
In-process sliding-window rate limiting.

State lives in this process, which matches the single API worker the app is
deployed with. Running several replicas multiplies every limit by the replica
count; move the windows to Redis before scaling out.
"""

import time
from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from typing import Hashable

from fastapi import Depends, HTTPException, status

from ..config import settings
from ..models.user import User
from .auth import get_current_user_required


class SlidingWindowLimiter:
    """Allow at most `limit` hits per key in any `window_seconds` span."""

    def __init__(self, window_seconds: float = 60.0, max_keys: int = 10_000):
        self._window_seconds = window_seconds
        self._max_keys = max_keys
        self._hits: OrderedDict[Hashable, deque[float]] = OrderedDict()
        self._lock = Lock()

    def check(self, key: Hashable, limit: int) -> None:
        """Record a hit for `key`, raising 429 once the window is full."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            self._hits.move_to_end(key)
            while hits and now - hits[0] >= self._window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, ceil(self._window_seconds - (now - hits[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again shortly.",
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(now)
            # Bounded memory: the least recently seen key is evicted first.
            if len(self._hits) > self._max_keys:
                self._hits.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


# Model calls cost money and tens of seconds each, so they get a much smaller
# budget than ordinary API traffic.
AI_REQUESTS_PER_MINUTE = 20

ai_request_limiter = SlidingWindowLimiter()


def limit_ai_requests(current_user: User = Depends(get_current_user_required)) -> None:
    """Bound how often one account can trigger model calls, across AI routes."""
    ai_request_limiter.check(
        current_user.id, min(settings.rate_limit_per_minute, AI_REQUESTS_PER_MINUTE)
    )
