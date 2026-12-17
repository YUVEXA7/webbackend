"""Course catalog response schemas."""

from __future__ import annotations

import uuid

from pydantic import BaseModel


class CourseSummary(BaseModel):
    id: uuid.UUID
    slug: str
    sort_order: int
    title: str
    badge: str
    summary: str
    topics_label: str
    card_tags: list[str]
    meta: str
    price_paise: int | None
    checkout_available: bool


class CourseModuleSummary(BaseModel):
    """Public module metadata; video fields stay internal until playback."""

    id: uuid.UUID
    position: int
    title: str
    description: str | None


class CourseDetail(CourseSummary):
    intro: str
    roles_label: str | None
    roles: list[str]
    projects_label: str | None
    projects: list[str]
    note: str | None
    modules: list[CourseModuleSummary]
