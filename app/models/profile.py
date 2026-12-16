"""Profile model linked one-to-one with Supabase Auth users."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Profile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Student or admin profile.

    Rows are created from ``auth.users`` by a database trigger. Authorization
    reads ``role`` from this table, never from editable Supabase user metadata.
    """

    __tablename__ = "profiles"

    email: Mapped[str | None] = mapped_column(Text)
    full_name: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="student",
        server_default=text("'student'"),
    )

    __table_args__ = (CheckConstraint("role IN ('student', 'admin')", name="role_valid"),)
