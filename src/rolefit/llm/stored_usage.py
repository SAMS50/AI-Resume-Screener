import threading
from collections.abc import Callable
from datetime import date

from sqlalchemy import Date, Engine, bindparam, text

from rolefit.llm.usage import today_utc

CREATE_TABLE = text(
    """
    CREATE TABLE IF NOT EXISTS daily_ai_usage (
        day DATE PRIMARY KEY,
        analyses INTEGER NOT NULL
    )
    """
)
# One statement, so parallel requests cannot pass the limit together.
RESERVE = text(
    """
    INSERT INTO daily_ai_usage (day, analyses) VALUES (:day, 1)
    ON CONFLICT (day) DO UPDATE SET analyses = daily_ai_usage.analyses + 1
    WHERE daily_ai_usage.analyses < :limit
    RETURNING analyses
    """
).bindparams(bindparam("day", type_=Date))


class DatabaseDailyUsage:
    """Keeps the count in a database, so it survives restarts and deployments."""

    def __init__(
        self, engine: Engine, limit: int, today: Callable[[], date] = today_utc
    ) -> None:
        self._engine = engine
        self._limit = limit
        self._today = today
        self._has_table = False
        self._table_lock = threading.Lock()

    def reserve(self) -> bool:
        if self._limit <= 0:
            return False
        self._create_table()
        with self._engine.begin() as connection:
            result = connection.execute(
                RESERVE, {"day": self._today(), "limit": self._limit}
            )
            return result.first() is not None

    def _create_table(self) -> None:
        # Runs on first use, so the application starts without the database.
        with self._table_lock:
            if self._has_table:
                return
            with self._engine.begin() as connection:
                connection.execute(CREATE_TABLE)
            self._has_table = True
