"""Integration tests for the idempotent course catalog seed."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.seed import SeedResult, seed_courses
from app.models.course import Course, Module


async def test_seed_inserts_six_courses_and_modules_without_prices(
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        result = await seed_courses(db_session)
        courses = (await db_session.scalars(select(Course).order_by(Course.sort_order))).all()
        modules = (
            await db_session.scalars(select(Module).order_by(Module.course_id, Module.position))
        ).all()

    assert result == SeedResult(
        courses_created=6,
        courses_updated=0,
        modules_created=52,
        modules_updated=0,
    )
    assert [course.slug for course in courses] == [
        "generative-ai-llm-engineering",
        "ai-engineering",
        "data-analytics-business-intelligence",
        "cybersecurity-ethical-hacking",
        "ai-powered-digital-marketing-growth",
        "embedded-systems",
    ]
    assert [course.sort_order for course in courses] == [1, 2, 3, 4, 5, 6]
    assert all(course.price_paise is None for course in courses)
    assert all(course.is_published is True for course in courses)

    analytics = next(
        course for course in courses if course.slug == "data-analytics-business-intelligence"
    )
    assert analytics.topics_label == "Course components"
    assert analytics.roles_label is None
    assert analytics.roles == []
    assert analytics.projects_label == "Practical project examples"
    assert len(analytics.projects) == 6
    assert analytics.note is not None

    assert len(modules) == 52
    assert all(module.video_provider is None for module in modules)
    assert all(module.video_asset_id is None for module in modules)
    assert all(module.video_status == "pending" for module in modules)
    assert all(module.is_published is True for module in modules)


async def test_reseed_is_idempotent_and_preserves_prices_publication_and_video(
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        first = await seed_courses(db_session)
    assert first.courses_created == 6
    assert first.modules_created == 52

    async with db_session.begin():
        second = await seed_courses(db_session)
    assert second == SeedResult()

    async with db_session.begin():
        course = await db_session.scalar(select(Course).where(Course.slug == "embedded-systems"))
        assert course is not None
        module = await db_session.scalar(
            select(Module).where(
                Module.course_id == course.id,
                Module.position == 1,
            )
        )
        assert module is not None

        course.price_paise = 987654
        course.is_published = False
        course.summary = "Temporarily edited"
        module.title = "Temporarily edited module"
        module.is_published = False
        module.video_provider = "bunny"
        module.video_asset_id = "bunny-asset-001"
        module.video_status = "ready"
        module.duration_seconds = 1234

    async with db_session.begin():
        third = await seed_courses(db_session)

    assert third == SeedResult(
        courses_created=0,
        courses_updated=1,
        modules_created=0,
        modules_updated=1,
    )

    async with db_session.begin():
        await db_session.refresh(course)
        await db_session.refresh(module)
        assert course.price_paise == 987654
        assert course.is_published is False
        assert course.summary == (
            "Program microcontrollers and bring hardware–software products to life."
        )
        assert module.title == "Embedded C Programming"
        assert module.is_published is False
        assert module.video_provider == "bunny"
        assert module.video_asset_id == "bunny-asset-001"
        assert module.video_status == "ready"
        assert module.duration_seconds == 1234
        assert await db_session.scalar(select(Module).where(Module.id == module.id)) is not None
