"""Idempotent course catalog seed.

Run after ``alembic upgrade head``::

    python -m app.db.seed

The seed inserts missing courses and modules, refreshes descriptive catalog
fields on existing courses, and updates module titles by position. It never
changes ``courses.price_paise``, ``courses.is_published``, module publication,
or module video metadata, and it never deletes extra records.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.seed_data import SEED_COURSES, SeedCourse
from app.models.course import Course, Module

logger = logging.getLogger("app.seed")


@dataclass(frozen=True, slots=True)
class SeedResult:
    courses_created: int = 0
    courses_updated: int = 0
    modules_created: int = 0
    modules_updated: int = 0


def _course_values(seed: SeedCourse) -> dict[str, object]:
    return {
        "slug": seed.slug,
        "sort_order": seed.sort_order,
        "title": seed.title,
        "badge": seed.badge,
        "summary": seed.summary,
        "intro": seed.intro,
        "topics_label": seed.topics_label,
        "roles_label": seed.roles_label,
        "projects_label": seed.projects_label,
        "note": seed.note,
        "roles": list(seed.roles),
        "projects": list(seed.projects),
        "card_tags": list(seed.card_tags),
        "meta": seed.meta,
    }


async def seed_courses(session: AsyncSession) -> SeedResult:
    """Apply the canonical catalog inside the caller's transaction."""

    courses_created = 0
    courses_updated = 0
    modules_created = 0
    modules_updated = 0

    for seed in SEED_COURSES:
        values = _course_values(seed)
        course = await session.scalar(select(Course).where(Course.slug == seed.slug))

        if course is None:
            course = Course(
                **values,
                price_paise=None,
                is_published=True,
            )
            session.add(course)
            await session.flush()
            courses_created += 1
        else:
            changed = False
            for field, value in values.items():
                if getattr(course, field) != value:
                    setattr(course, field, value)
                    changed = True
            if changed:
                courses_updated += 1

        existing_modules = (
            await session.scalars(
                select(Module).where(Module.course_id == course.id).order_by(Module.position)
            )
        ).all()
        modules_by_position = {module.position: module for module in existing_modules}

        for position, topic in enumerate(seed.topics, start=1):
            module = modules_by_position.get(position)
            if module is None:
                session.add(
                    Module(
                        course_id=course.id,
                        position=position,
                        title=topic,
                        is_published=True,
                    )
                )
                modules_created += 1
            elif module.title != topic:
                module.title = topic
                modules_updated += 1

    await session.flush()
    return SeedResult(
        courses_created=courses_created,
        courses_updated=courses_updated,
        modules_created=modules_created,
        modules_updated=modules_updated,
    )


async def seed_database(database_url: str) -> SeedResult:
    """Open an engine/session, seed atomically, and dispose the engine."""

    engine = create_async_engine(database_url, pool_pre_ping=True)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session, session.begin():
            return await seed_courses(session)
    finally:
        await engine.dispose()


def main() -> int:
    settings = get_settings()
    if not settings.database_url:
        print(
            "DATABASE_URL is required. Set it to a postgresql+asyncpg:// connection string.",
            file=sys.stderr,
        )
        return 1

    configure_logging(settings)
    result = asyncio.run(seed_database(settings.database_url))
    logger.info(
        "seed.completed",
        extra={
            "courses_created": result.courses_created,
            "courses_updated": result.courses_updated,
            "modules_created": result.modules_created,
            "modules_updated": result.modules_updated,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
