"""Contact form submission model."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ContactSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Enquiry submitted through the public website contact form."""

    __tablename__ = "contact_submissions"

    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="new",
        server_default=text("'new'"),
    )

    __table_args__ = (
        CheckConstraint("status IN ('new', 'read', 'resolved', 'spam')", name="status_valid"),
        CheckConstraint("length(btrim(name)) > 0", name="name_nonempty"),
        CheckConstraint("length(btrim(email)) > 0", name="email_nonempty"),
        CheckConstraint("length(btrim(message)) > 0", name="message_nonempty"),
        Index("ix_contact_submissions_status_created_at", "status", "created_at"),
    )
