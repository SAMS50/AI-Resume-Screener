import threading
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Protocol


def today_utc() -> date:
    return datetime.now(UTC).date()


class DailyUsage(Protocol):
    def reserve(self) -> bool:
        """Count one analysis, or return False when today's limit is used up."""


class InMemoryDailyUsage:
    """Loses its count on restart, so it cannot protect a public deployment."""

    def __init__(self, limit: int, today: Callable[[], date] = today_utc) -> None:
        self._limit = limit
        self._today = today
        self._day = today()
        self._count = 0
        self._lock = threading.Lock()

    def reserve(self) -> bool:
        with self._lock:
            if self._today() != self._day:
                self._day = self._today()
                self._count = 0
            if self._count >= self._limit:
                return False
            self._count += 1
            return True
