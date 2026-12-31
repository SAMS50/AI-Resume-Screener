from datetime import date

from sqlalchemy.orm import Mapped, mapped_column

from rolefit.models.base import Base


class DailyAIUsage(Base):
    __tablename__ = "daily_ai_usage"

    day: Mapped[date] = mapped_column(primary_key=True)
    analyses: Mapped[int]
