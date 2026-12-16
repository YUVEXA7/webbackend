"""Unit tests for schema metadata and the canonical seed catalog."""

from __future__ import annotations

from app.db.base import Base
from app.db.seed_data import SEED_COURSES, SeedCourse
from app.models.course import Course, Module

EXPECTED_TABLES = {
    "profiles",
    "courses",
    "modules",
    "enrollments",
    "module_progress",
    "orders",
    "payments",
    "payment_events",
    "refunds",
    "contact_submissions",
    "audit_logs",
}


def test_metadata_registers_every_application_table() -> None:
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_course_price_is_nullable_and_video_fields_exist() -> None:
    assert Course.__table__.c.price_paise.nullable is True
    assert Module.__table__.c.video_provider.nullable is True
    assert Module.__table__.c.video_asset_id.nullable is True
    assert Module.__table__.c.video_status.nullable is False
    assert Module.__table__.c.duration_seconds.nullable is True


def test_seed_catalog_matches_existing_six_courses() -> None:
    assert len(SEED_COURSES) == 6
    assert len({course.slug for course in SEED_COURSES}) == 6
    assert [course.sort_order for course in SEED_COURSES] == [1, 2, 3, 4, 5, 6]
    assert [course.slug for course in SEED_COURSES] == [
        "generative-ai-llm-engineering",
        "ai-engineering",
        "data-analytics-business-intelligence",
        "cybersecurity-ethical-hacking",
        "ai-powered-digital-marketing-growth",
        "embedded-systems",
    ]
    assert [len(course.topics) for course in SEED_COURSES] == [6, 6, 10, 9, 10, 11]
    assert sum(len(course.topics) for course in SEED_COURSES) == 52


def test_seed_catalog_has_no_price_field_and_preserves_catalog_quirks() -> None:
    assert "price_paise" not in SeedCourse.__dataclass_fields__
    assert "fee" not in SeedCourse.__dataclass_fields__

    by_slug = {course.slug: course for course in SEED_COURSES}
    analytics = by_slug["data-analytics-business-intelligence"]
    assert analytics.title == "Data Analytics & Business Intelligence"
    assert analytics.topics_label == "Course components"
    assert analytics.roles_label is None
    assert analytics.roles == ()
    assert analytics.projects_label == "Practical project examples"
    assert len(analytics.projects) == 6
    assert analytics.note is not None

    first = by_slug["generative-ai-llm-engineering"]
    assert first.roles_label == "Potential roles"
    assert first.projects_label is None
    assert first.projects == ()
    assert first.note is None
