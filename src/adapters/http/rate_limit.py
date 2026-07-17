"""In-process sliding-window rate limiter.

Stdlib only — no Redis or external store — so it is single-process by design.
Each client key owns a deque of monotonic timestamps; timestamps older than the
window are evicted on every check, and the request is allowed only while the
window holds fewer than the configured maximum.
"""

import threading
import time
from collections import defaultdict, deque

from litestar.connection import ASGIConnection
from litestar.exceptions import TooManyRequestsException
from litestar.handlers.base import BaseRouteHandler

RATE_LIMITER_STATE_KEY = "rate_limiter"
UNKNOWN_CLIENT_KEY = "unknown"


class SlidingWindowRateLimiter:
    """Counts requests per key within a rolling time window."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_requests:
                return False
            bucket.append(now)
            return True


def rate_limit_guard(connection: ASGIConnection, _handler: BaseRouteHandler) -> None:
    limiter: SlidingWindowRateLimiter = getattr(connection.app.state, RATE_LIMITER_STATE_KEY)
    client = connection.client
    key = client.host if client else UNKNOWN_CLIENT_KEY
    if not limiter.allow(key):
        raise TooManyRequestsException(detail="Rate limit exceeded. Try again shortly.")
