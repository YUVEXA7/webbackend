"""Health check endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.errors import AppError
from app.db.session import Database
from app.schemas.health import LiveResponse, ReadinessChecks, ReadyResponse

router = APIRouter(tags=["health"])


def get_database(request: Request) -> Database:
    return request.app.state.database


@router.get("/health/live", response_model=LiveResponse, summary="Liveness probe")
async def live(request: Request) -> LiveResponse:
    settings = request.app.state.settings
    return LiveResponse(status="ok", service=settings.app_name, version=settings.app_version)


@router.get(
    "/health/ready",
    response_model=ReadyResponse,
    summary="Readiness probe",
    responses={503: {"description": "Service is not ready"}},
)
async def ready(
    database: Annotated[Database, Depends(get_database)],
) -> ReadyResponse:
    if not await database.ping():
        raise AppError(
            status_code=503,
            code="service_unavailable",
            message="Service is not ready.",
            details={"database": "unavailable"},
        )
    return ReadyResponse(status="ok", checks=ReadinessChecks(database="ok"))
