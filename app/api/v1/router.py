"""Versioned API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import contact, courses, me

api_v1_router = APIRouter()
api_v1_router.include_router(courses.router)
api_v1_router.include_router(me.router)
api_v1_router.include_router(contact.router)
