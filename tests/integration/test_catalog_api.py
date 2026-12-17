"""Integration tests for the public course catalog API."""

from __future__ import annotations

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.seed import seed_courses
from app.models.course import Course, Module

COURSE_SUMMARY_KEYS = {
    "id",
    "slug",
    "sort_order",
    "title",
    "badge",
    "summary",
    "topics_label",
    "card_tags",
    "meta",
    "price_paise",
    "checkout_available",
}

COURSE_DETAIL_KEYS = COURSE_SUMMARY_KEYS | {
    "intro",
    "roles_label",
    "roles",
    "projects_label",
    "projects",
    "note",
    "modules",
}

MODULE_KEYS = {"id", "position", "title", "description"}


async def test_list_courses_returns_seeded_published_catalog_without_prices(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        await seed_courses(db_session)

    response = await api_client.get("/api/v1/courses")

    assert response.status_code == 200
    courses = response.json()
    assert isinstance(courses, list)
    assert len(courses) == 6
    assert [course["slug"] for course in courses] == [
        "generative-ai-llm-engineering",
        "ai-engineering",
        "data-analytics-business-intelligence",
        "cybersecurity-ethical-hacking",
        "ai-powered-digital-marketing-growth",
        "embedded-systems",
    ]
    assert [course["sort_order"] for course in courses] == [1, 2, 3, 4, 5, 6]
    for course in courses:
        assert set(course) == COURSE_SUMMARY_KEYS
        assert course["price_paise"] is None
        assert course["checkout_available"] is False
        assert "is_published" not in course


async def test_course_detail_returns_public_modules_without_video_fields(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        await seed_courses(db_session)

    response = await api_client.get("/api/v1/courses/embedded-systems")

    assert response.status_code == 200
    course = response.json()
    assert set(course) == COURSE_DETAIL_KEYS
    assert course["slug"] == "embedded-systems"
    assert course["title"] == "Embedded Systems"
    assert course["price_paise"] is None
    assert course["checkout_available"] is False
    assert len(course["modules"]) == 11
    assert [module["position"] for module in course["modules"]] == list(range(1, 12))
    assert course["modules"][0]["title"] == "Embedded C Programming"
    for module in course["modules"]:
        assert set(module) == MODULE_KEYS
        assert "video_provider" not in module
        assert "video_asset_id" not in module
        assert "video_status" not in module
        assert "duration_seconds" not in module


async def test_course_detail_preserves_catalog_quirks(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    async with db_session.begin():
        await seed_courses(db_session)

    response = await api_client.get("/api/v1/courses/data-analytics-business-intelligence")

    assert response.status_code == 200
    course = response.json()
    assert course["topics_label"] == "Course components"
    assert course["roles_label"] is None
    assert course["roles"] == []
    assert course["projects_label"] == "Practical project examples"
    assert len(course["projects"]) == 6
    assert course["note"] is not None
    assert len(course["modules"]) == 10


async def test_unpublished_courses_and_modules_are_hidden(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    db_engine: AsyncEngine,
) -> None:
    async with db_session.begin():
        await seed_courses(db_session)

    async with db_engine.begin() as connection:
        await connection.execute(
            update(Course).where(Course.slug == "ai-engineering").values(is_published=False)
        )
        await connection.execute(
            update(Module)
            .where(
                Module.course_id
                == select(Course.id).where(Course.slug == "embedded-systems").scalar_subquery(),
                Module.position == 1,
            )
            .values(is_published=False)
        )

    list_response = await api_client.get("/api/v1/courses")
    assert list_response.status_code == 200
    slugs = [course["slug"] for course in list_response.json()]
    assert "ai-engineering" not in slugs
    assert len(slugs) == 5

    hidden_response = await api_client.get("/api/v1/courses/ai-engineering")
    assert hidden_response.status_code == 404
    assert hidden_response.json()["error"]["code"] == "course_not_found"

    detail_response = await api_client.get("/api/v1/courses/embedded-systems")
    assert detail_response.status_code == 200
    positions = [module["position"] for module in detail_response.json()["modules"]]
    assert positions == list(range(2, 12))


async def test_unknown_course_slug_returns_envelope(
    api_client: httpx.AsyncClient,
) -> None:
    response = await api_client.get("/api/v1/courses/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "course_not_found"
    assert body["error"]["message"] == "Course not found."
    assert body["error"]["request_id"] == response.headers["x-request-id"]
