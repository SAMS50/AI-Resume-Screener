import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from rolefit.models.base import Base, CreatedAt


class Role(StrEnum):
    ADMIN = "ADMIN"
    USER = "USER"


class User(CreatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('ADMIN', 'USER')", name="role"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default=Role.USER)
    # Raising the number ends every session issued before.
    session_version: Mapped[int] = mapped_column(default=1, server_default="1")
