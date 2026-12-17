"""Public course catalog endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.errors import AppError
from app.models.course import Course, Module
from app.schemas.course import CourseDetail, CourseModuleSummary, CourseSummary

router = APIRouter(prefix="/courses", tags=["courses"])


def _checkout_available(course: Course) -> bool:
    return course.price_paise is not None


def _to_summary(course: Course) -> CourseSummary:
    return CourseSummary(
        id=course.id,
        slug=course.slug,
        sort_order=course.sort_order,
        title=course.title,
        badge=course.badge,
        summary=course.summary,
        topics_label=course.topics_label,
        card_tags=course.card_tags,
        meta=course.meta,
        price_paise=course.price_paise,
        checkout_available=_checkout_available(course),
    )


@router.get("", response_model=list[CourseSummary], summary="List published courses")
async def list_courses(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CourseSummary]:
    courses = (
        await session.scalars(
            select(Course)
            .where(Course.is_published.is_(True))
            .order_by(Course.sort_order, Course.title)
        )
    ).all()
    return [_to_summary(course) for course in courses]


@router.get(
    "/{slug}",
    response_model=CourseDetail,
    summary="Get a published course",
    responses={404: {"description": "Course not found"}},
)
async def get_course(
    slug: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CourseDetail:
    course = await session.scalar(
        select(Course).where(
            Course.slug == slug,
            Course.is_published.is_(True),
        )
    )
    if course is None:
        raise AppError(
            status_code=404,
            code="course_not_found",
            message="Course not found.",
        )

    modules = (
        await session.scalars(
            select(Module)
            .where(
                Module.course_id == course.id,
                Module.is_published.is_(True),
            )
            .order_by(Module.position)
        )
    ).all()

    summary = _to_summary(course)
    return CourseDetail(
        **summary.model_dump(),
        intro=course.intro,
        roles_label=course.roles_label,
        roles=course.roles,
        projects_label=course.projects_label,
        projects=course.projects,
        note=course.note,
        modules=[
            CourseModuleSummary(
                id=module.id,
                position=module.position,
                title=module.title,
                description=module.description,
            )
            for module in modules
        ],
    )
