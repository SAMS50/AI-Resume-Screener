import math
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """Counts requests per key in memory, so counts are lost on restart."""

    def __init__(
        self,
        limit: int,
        window_seconds: float = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._next_cleanup = clock() + window_seconds

    def hit(self, key: str) -> int | None:
        """Record a request, or return the seconds to wait if it is not allowed."""
        now = self._clock()
        self._remove_idle_keys(now)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            oldest = hits[0] if hits else now
            return math.ceil(oldest + self._window - now)
        hits.append(now)
        return None

    def _remove_idle_keys(self, now: float) -> None:
        if now < self._next_cleanup:
            return
        self._next_cleanup = now + self._window
        self._hits = {
            key: hits
            for key, hits in self._hits.items()
            if hits and hits[-1] > now - self._window
        }
