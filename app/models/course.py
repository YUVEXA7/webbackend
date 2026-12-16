"""Course catalog and module models."""

from __future__ import annotations

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public course catalog entry.

    ``price_paise`` is nullable and stays NULL until an authoritative fee is
    supplied. Checkout must refuse orders for courses without a price.
    """

    __tablename__ = "courses"

    slug: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    badge: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    intro: Mapped[str] = mapped_column(Text, nullable=False)
    topics_label: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Topics covered",
        server_default=text("'Topics covered'"),
    )
    roles_label: Mapped[str | None] = mapped_column(Text)
    projects_label: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    roles: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    projects: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    card_tags: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    meta: Mapped[str] = mapped_column(Text, nullable=False)
    price_paise: Mapped[int | None] = mapped_column(Integer)
    is_published: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        UniqueConstraint("slug"),
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug_format"),
        CheckConstraint("sort_order > 0", name="sort_order_positive"),
        CheckConstraint(
            "price_paise IS NULL OR price_paise > 0",
            name="price_paise_positive",
        ),
        CheckConstraint("jsonb_typeof(roles) = 'array'", name="roles_array"),
        CheckConstraint("jsonb_typeof(projects) = 'array'", name="projects_array"),
        CheckConstraint("jsonb_typeof(card_tags) = 'array'", name="card_tags_array"),
        Index("ix_courses_published_sort_order", "is_published", "sort_order"),
    )


class Module(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ordered lesson module belonging to a course.

    Video metadata points at Bunny Stream; no video bytes or credentials are
    stored in Postgres. A module is playable only once ``video_status`` is
    ``ready`` and a video asset is associated.
    """

    __tablename__ = "modules"

    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    video_provider: Mapped[str | None] = mapped_column(Text)
    video_asset_id: Mapped[str | None] = mapped_column(Text)
    video_status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    is_published: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        UniqueConstraint("course_id", "position"),
        CheckConstraint("position > 0", name="position_positive"),
        CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="duration_seconds_positive",
        ),
        CheckConstraint(
            "video_provider IS NULL OR video_provider = 'bunny'",
            name="video_provider_valid",
        ),
        CheckConstraint(
            "video_status IN ('pending', 'processing', 'ready', 'failed')",
            name="video_status_valid",
        ),
        CheckConstraint(
            "(video_provider IS NULL) = (video_asset_id IS NULL)",
            name="video_reference_pair",
        ),
        CheckConstraint(
            "video_asset_id IS NULL OR length(btrim(video_asset_id)) > 0",
            name="video_asset_id_nonempty",
        ),
        CheckConstraint(
            "video_status <> 'ready' OR video_asset_id IS NOT NULL",
            name="ready_video_has_asset",
        ),
        Index(
            "uq_modules_video_asset_id_not_null",
            "video_asset_id",
            unique=True,
            postgresql_where=text("video_asset_id IS NOT NULL"),
        ),
    )
