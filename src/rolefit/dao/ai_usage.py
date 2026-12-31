from collections.abc import Callable
from datetime import date

from sqlalchemy import Date, Engine, bindparam, text

from rolefit.llm.usage import today_utc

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
    def __init__(
        self, engine: Engine, limit: int, today: Callable[[], date] = today_utc
    ) -> None:
        self._engine = engine
        self._limit = limit
        self._today = today

    def reserve(self) -> bool:
        if self._limit <= 0:
            return False
        with self._engine.begin() as connection:
            result = connection.execute(
                RESERVE, {"day": self._today(), "limit": self._limit}
            )
            return result.first() is not None
