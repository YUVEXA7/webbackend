"""Razorpay order, payment, webhook event, and refund models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Order(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Purchase intent for a course, backed by a Razorpay order."""

    __tablename__ = "orders"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
    )
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="INR",
        server_default=text("'INR'"),
    )
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    razorpay_order_id: Mapped[str | None] = mapped_column(Text)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="amount_paise_positive"),
        CheckConstraint("currency = 'INR'", name="currency_inr"),
        CheckConstraint(
            "status IN ('pending', 'created', 'paid', 'cancelled', 'expired')",
            name="status_valid",
        ),
        CheckConstraint(
            "(status = 'paid') = (paid_at IS NOT NULL)",
            name="paid_at_matches_status",
        ),
        CheckConstraint(
            "razorpay_order_id IS NULL OR length(btrim(razorpay_order_id)) > 0",
            name="razorpay_order_id_nonempty",
        ),
        Index(
            "uq_orders_razorpay_order_id_not_null",
            "razorpay_order_id",
            unique=True,
            postgresql_where=text("razorpay_order_id IS NOT NULL"),
        ),
        Index("ix_orders_user_id_created_at", "user_id", "created_at"),
        Index("ix_orders_course_id", "course_id"),
        Index("ix_orders_status", "status"),
    )


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Verified Razorpay payment attempt against an order."""

    __tablename__ = "payments"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        nullable=False,
    )
    razorpay_payment_id: Mapped[str] = mapped_column(Text, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="INR",
        server_default=text("'INR'"),
    )
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="created",
        server_default=text("'created'"),
    )
    method: Mapped[str | None] = mapped_column(Text)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("razorpay_payment_id"),
        CheckConstraint("amount_paise > 0", name="amount_paise_positive"),
        CheckConstraint("currency = 'INR'", name="currency_inr"),
        CheckConstraint(
            "status IN ('created', 'authorized', 'captured', 'failed', "
            "'refunded', 'partially_refunded')",
            name="status_valid",
        ),
        CheckConstraint(
            "length(btrim(razorpay_payment_id)) > 0",
            name="razorpay_payment_id_nonempty",
        ),
        Index("ix_payments_order_id", "order_id"),
        Index("ix_payments_status", "status"),
    )


class PaymentEvent(UUIDPrimaryKeyMixin, Base):
    """Durably stored, signature-verified Razorpay webhook event.

    ``razorpay_event_id`` is unique so repeated deliveries are idempotent.
    """

    __tablename__ = "payment_events"

    razorpay_event_id: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="received",
        server_default=text("'received'"),
    )
    processing_error: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("razorpay_event_id"),
        CheckConstraint(
            "length(btrim(razorpay_event_id)) > 0",
            name="razorpay_event_id_nonempty",
        ),
        CheckConstraint("length(btrim(event_type)) > 0", name="event_type_nonempty"),
        CheckConstraint(
            "status IN ('received', 'processed', 'ignored', 'failed')",
            name="status_valid",
        ),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="payload_object"),
        Index("ix_payment_events_status", "status"),
        Index("ix_payment_events_received_at", "received_at"),
    )


class Refund(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Razorpay refund created against a payment."""

    __tablename__ = "refunds"

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    razorpay_refund_id: Mapped[str] = mapped_column(Text, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    reason: Mapped[str | None] = mapped_column(Text)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="SET NULL"),
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("razorpay_refund_id"),
        CheckConstraint("amount_paise > 0", name="amount_paise_positive"),
        CheckConstraint(
            "status IN ('pending', 'processed', 'failed')",
            name="status_valid",
        ),
        CheckConstraint(
            "length(btrim(razorpay_refund_id)) > 0",
            name="razorpay_refund_id_nonempty",
        ),
        CheckConstraint(
            "status <> 'processed' OR processed_at IS NOT NULL",
            name="processed_has_timestamp",
        ),
        Index("ix_refunds_payment_id", "payment_id"),
        Index("ix_refunds_status", "status"),
    )
