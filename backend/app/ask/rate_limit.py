from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock


class RateLimitExceededError(Exception):
    """Raised when a user exceeds the configured Ask AI request rate."""

    def __init__(self, retry_after_seconds: float | str = 1.0) -> None:
        try:
            parsed = float(retry_after_seconds)
        except (TypeError, ValueError):
            parsed = 1.0
        self.retry_after_seconds = max(0.0, parsed)
        super().__init__("Rate limit exceeded.")


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by user id."""

    def __init__(
        self,
        *,
        max_requests: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be at least 1.")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be greater than 0.")
        self._max_requests = int(max_requests)
        self._window_seconds = float(window_seconds)
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        """Record a request for key or raise RateLimitExceededError when over the limit."""
        normalized_key = str(key)
        now = self._clock()
        with self._lock:
            hits = self._hits[normalized_key]
            cutoff = now - self._window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self._max_requests:
                retry_after = max(0.001, hits[0] + self._window_seconds - now)
                raise RateLimitExceededError(retry_after)
            hits.append(now)

    def reset(self) -> None:
        """Clear all recorded requests (useful for tests)."""
        with self._lock:
            self._hits.clear()
