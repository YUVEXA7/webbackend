"""Authenticated student profile endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile, get_session
from app.models.profile import Profile
from app.schemas.profile import ProfileResponse, ProfileUpdateRequest

router = APIRouter(prefix="/me", tags=["profile"])

_UPDATABLE_PROFILE_FIELDS = ("full_name", "phone")


@router.get(
    "",
    response_model=ProfileResponse,
    summary="Get the current user's profile",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Profile not found"},
    },
)
async def get_me(
    profile: Annotated[Profile, Depends(get_current_profile)],
) -> ProfileResponse:
    return ProfileResponse.model_validate(profile)


@router.patch(
    "",
    response_model=ProfileResponse,
    summary="Update the current user's profile",
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Profile not found"},
    },
)
async def update_me(
    payload: ProfileUpdateRequest,
    profile: Annotated[Profile, Depends(get_current_profile)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ProfileResponse:
    changed = False
    for field in _UPDATABLE_PROFILE_FIELDS:
        if field not in payload.model_fields_set:
            continue
        value = getattr(payload, field)
        if getattr(profile, field) != value:
            setattr(profile, field, value)
            changed = True

    if changed:
        await session.commit()
        await session.refresh(profile)

    return ProfileResponse.model_validate(profile)
