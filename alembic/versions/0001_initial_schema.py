"""Create application schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-16
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _id_column() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        nullable=False,
    )


def _timestamp_columns() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "profiles",
        _id_column(),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("full_name", sa.Text(), nullable=True),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column(
            "role",
            sa.Text(),
            server_default=sa.text("'student'"),
            nullable=False,
        ),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_profiles"),
        sa.CheckConstraint(
            "role IN ('student', 'admin')",
            name="ck_profiles_role_valid",
        ),
    )

    op.create_table(
        "courses",
        _id_column(),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("badge", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("intro", sa.Text(), nullable=False),
        sa.Column(
            "topics_label",
            sa.Text(),
            server_default=sa.text("'Topics covered'"),
            nullable=False,
        ),
        sa.Column("roles_label", sa.Text(), nullable=True),
        sa.Column("projects_label", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "roles",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "projects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "card_tags",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.Column("price_paise", sa.Integer(), nullable=True),
        sa.Column(
            "is_published",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_courses"),
        sa.UniqueConstraint("slug", name="uq_courses_slug"),
        sa.CheckConstraint(
            "slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
            name="ck_courses_slug_format",
        ),
        sa.CheckConstraint("sort_order > 0", name="ck_courses_sort_order_positive"),
        sa.CheckConstraint(
            "price_paise IS NULL OR price_paise > 0",
            name="ck_courses_price_paise_positive",
        ),
        sa.CheckConstraint("jsonb_typeof(roles) = 'array'", name="ck_courses_roles_array"),
        sa.CheckConstraint(
            "jsonb_typeof(projects) = 'array'",
            name="ck_courses_projects_array",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(card_tags) = 'array'",
            name="ck_courses_card_tags_array",
        ),
    )
    op.create_index(
        "ix_courses_published_sort_order",
        "courses",
        ["is_published", "sort_order"],
        unique=False,
    )

    op.create_table(
        "modules",
        _id_column(),
        sa.Column("course_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("video_provider", sa.Text(), nullable=True),
        sa.Column("video_asset_id", sa.Text(), nullable=True),
        sa.Column(
            "video_status",
            sa.Text(),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "is_published",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_modules"),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_modules_course_id_courses",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "course_id",
            "position",
            name="uq_modules_course_id_position",
        ),
        sa.CheckConstraint("position > 0", name="ck_modules_position_positive"),
        sa.CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="ck_modules_duration_seconds_positive",
        ),
        sa.CheckConstraint(
            "video_provider IS NULL OR video_provider = 'bunny'",
            name="ck_modules_video_provider_valid",
        ),
        sa.CheckConstraint(
            "video_status IN ('pending', 'processing', 'ready', 'failed')",
            name="ck_modules_video_status_valid",
        ),
        sa.CheckConstraint(
            "(video_provider IS NULL) = (video_asset_id IS NULL)",
            name="ck_modules_video_reference_pair",
        ),
        sa.CheckConstraint(
            "video_asset_id IS NULL OR length(btrim(video_asset_id)) > 0",
            name="ck_modules_video_asset_id_nonempty",
        ),
        sa.CheckConstraint(
            "video_status <> 'ready' OR video_asset_id IS NOT NULL",
            name="ck_modules_ready_video_has_asset",
        ),
    )
    op.create_index(
        "uq_modules_video_asset_id_not_null",
        "modules",
        ["video_asset_id"],
        unique=True,
        postgresql_where=sa.text("video_asset_id IS NOT NULL"),
    )

    op.create_table(
        "enrollments",
        _id_column(),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("course_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.Text(),
            server_default=sa.text("'manual'"),
            nullable=False,
        ),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_enrollments"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name="fk_enrollments_user_id_profiles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_enrollments_course_id_courses",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "user_id",
            "course_id",
            name="uq_enrollments_user_id_course_id",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'revoked')",
            name="ck_enrollments_status_valid",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'razorpay')",
            name="ck_enrollments_source_valid",
        ),
        sa.CheckConstraint(
            "(status = 'active' AND revoked_at IS NULL AND revocation_reason IS NULL) "
            "OR (status = 'revoked' AND revoked_at IS NOT NULL)",
            name="ck_enrollments_revocation_consistent",
        ),
    )
    op.create_index(
        "ix_enrollments_user_id_status",
        "enrollments",
        ["user_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_enrollments_course_id",
        "enrollments",
        ["course_id"],
        unique=False,
    )

    op.create_table(
        "module_progress",
        _id_column(),
        sa.Column("enrollment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("module_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_module_progress"),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name="fk_module_progress_enrollment_id_enrollments",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["modules.id"],
            name="fk_module_progress_module_id_modules",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "enrollment_id",
            "module_id",
            name="uq_module_progress_enrollment_id_module_id",
        ),
    )
    op.create_index(
        "ix_module_progress_module_id",
        "module_progress",
        ["module_id"],
        unique=False,
    )

    op.create_table(
        "orders",
        _id_column(),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("course_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.Text(),
            server_default=sa.text("'INR'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("razorpay_order_id", sa.Text(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_orders"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name="fk_orders_user_id_profiles",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_orders_course_id_courses",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "amount_paise > 0",
            name="ck_orders_amount_paise_positive",
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_orders_currency_inr"),
        sa.CheckConstraint(
            "status IN ('pending', 'created', 'paid', 'cancelled', 'expired')",
            name="ck_orders_status_valid",
        ),
        sa.CheckConstraint(
            "(status = 'paid') = (paid_at IS NOT NULL)",
            name="ck_orders_paid_at_matches_status",
        ),
        sa.CheckConstraint(
            "razorpay_order_id IS NULL OR length(btrim(razorpay_order_id)) > 0",
            name="ck_orders_razorpay_order_id_nonempty",
        ),
    )
    op.create_index(
        "uq_orders_razorpay_order_id_not_null",
        "orders",
        ["razorpay_order_id"],
        unique=True,
        postgresql_where=sa.text("razorpay_order_id IS NOT NULL"),
    )
    op.create_index(
        "ix_orders_user_id_created_at",
        "orders",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_orders_course_id", "orders", ["course_id"], unique=False)
    op.create_index("ix_orders_status", "orders", ["status"], unique=False)

    op.create_table(
        "payments",
        _id_column(),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("razorpay_payment_id", sa.Text(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.Text(),
            server_default=sa.text("'INR'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'created'"),
            nullable=False,
        ),
        sa.Column("method", sa.Text(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_payments_order_id_orders",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "razorpay_payment_id",
            name="uq_payments_razorpay_payment_id",
        ),
        sa.CheckConstraint(
            "amount_paise > 0",
            name="ck_payments_amount_paise_positive",
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_payments_currency_inr"),
        sa.CheckConstraint(
            "status IN ('created', 'authorized', 'captured', 'failed', "
            "'refunded', 'partially_refunded')",
            name="ck_payments_status_valid",
        ),
        sa.CheckConstraint(
            "length(btrim(razorpay_payment_id)) > 0",
            name="ck_payments_razorpay_payment_id_nonempty",
        ),
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"], unique=False)
    op.create_index("ix_payments_status", "payments", ["status"], unique=False)

    op.create_table(
        "payment_events",
        _id_column(),
        sa.Column("razorpay_event_id", sa.Text(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'received'"),
            nullable=False,
        ),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_payment_events"),
        sa.UniqueConstraint(
            "razorpay_event_id",
            name="uq_payment_events_razorpay_event_id",
        ),
        sa.CheckConstraint(
            "length(btrim(razorpay_event_id)) > 0",
            name="ck_payment_events_razorpay_event_id_nonempty",
        ),
        sa.CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_payment_events_event_type_nonempty",
        ),
        sa.CheckConstraint(
            "status IN ('received', 'processed', 'ignored', 'failed')",
            name="ck_payment_events_status_valid",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="ck_payment_events_payload_object",
        ),
    )
    op.create_index(
        "ix_payment_events_status",
        "payment_events",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_payment_events_received_at",
        "payment_events",
        ["received_at"],
        unique=False,
    )

    op.create_table(
        "refunds",
        _id_column(),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("razorpay_refund_id", sa.Text(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_refunds"),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name="fk_refunds_payment_id_payments",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["profiles.id"],
            name="fk_refunds_created_by_user_id_profiles",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "razorpay_refund_id",
            name="uq_refunds_razorpay_refund_id",
        ),
        sa.CheckConstraint(
            "amount_paise > 0",
            name="ck_refunds_amount_paise_positive",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'processed', 'failed')",
            name="ck_refunds_status_valid",
        ),
        sa.CheckConstraint(
            "length(btrim(razorpay_refund_id)) > 0",
            name="ck_refunds_razorpay_refund_id_nonempty",
        ),
        sa.CheckConstraint(
            "status <> 'processed' OR processed_at IS NOT NULL",
            name="ck_refunds_processed_has_timestamp",
        ),
    )
    op.create_index("ix_refunds_payment_id", "refunds", ["payment_id"], unique=False)
    op.create_index("ix_refunds_status", "refunds", ["status"], unique=False)

    op.create_table(
        "contact_submissions",
        _id_column(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'new'"),
            nullable=False,
        ),
        *_timestamp_columns(),
        sa.PrimaryKeyConstraint("id", name="pk_contact_submissions"),
        sa.CheckConstraint(
            "status IN ('new', 'read', 'resolved', 'spam')",
            name="ck_contact_submissions_status_valid",
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0",
            name="ck_contact_submissions_name_nonempty",
        ),
        sa.CheckConstraint(
            "length(btrim(email)) > 0",
            name="ck_contact_submissions_email_nonempty",
        ),
        sa.CheckConstraint(
            "length(btrim(message)) > 0",
            name="ck_contact_submissions_message_nonempty",
        ),
    )
    op.create_index(
        "ix_contact_submissions_status_created_at",
        "contact_submissions",
        ["status", "created_at"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        _id_column(),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["profiles.id"],
            name="fk_audit_logs_actor_user_id_profiles",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "length(btrim(action)) > 0",
            name="ck_audit_logs_action_nonempty",
        ),
        sa.CheckConstraint(
            "length(btrim(entity_type)) > 0",
            name="ck_audit_logs_entity_type_nonempty",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(details) = 'object'",
            name="ck_audit_logs_details_object",
        ),
    )
    op.create_index(
        "ix_audit_logs_actor_user_id",
        "audit_logs",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_entity_type_entity_id",
        "audit_logs",
        ["entity_type", "entity_id"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_created_at",
        "audit_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("contact_submissions")
    op.drop_table("refunds")
    op.drop_table("payment_events")
    op.drop_table("payments")
    op.drop_table("orders")
    op.drop_table("module_progress")
    op.drop_table("enrollments")
    op.drop_table("modules")
    op.drop_table("courses")
    op.drop_table("profiles")
