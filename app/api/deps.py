"""Shared FastAPI dependencies for database sessions and authentication."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    SupabaseJWTVerifier,
    TokenVerificationError,
    TokenVerificationUnavailable,
)
from app.core.errors import AppError
from app.db.session import Database
from app.models.profile import Profile

_bearer_scheme = HTTPBearer(auto_error=False)
_UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


async def get_session(
    request: Request,
) -> AsyncIterator[AsyncSession]:
    database: Database = request.app.state.database
    if not database.configured:
        raise AppError(
            status_code=503,
            code="service_unavailable",
            message="Database is not configured.",
        )
    async with database.session() as session:
        yield session


def get_jwt_verifier(request: Request) -> SupabaseJWTVerifier:
    verifier: SupabaseJWTVerifier = request.app.state.jwt_verifier
    return verifier


async def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    verifier: Annotated[SupabaseJWTVerifier, Depends(get_jwt_verifier)],
) -> uuid.UUID:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="Authentication is required.",
            headers=_UNAUTHORIZED_HEADERS,
        )

    try:
        return await verifier.verify(credentials.credentials)
    except TokenVerificationUnavailable as exc:
        raise AppError(
            status_code=503,
            code="auth_unavailable",
            message="Authentication service is temporarily unavailable.",
        ) from exc
    except TokenVerificationError as exc:
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="Invalid or expired authentication token.",
            headers=_UNAUTHORIZED_HEADERS,
        ) from exc


async def get_current_profile(
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise AppError(
            status_code=404,
            code="profile_not_found",
            message="Profile not found.",
        )
    return profile
