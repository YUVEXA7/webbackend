"""Public contact enquiry endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.models.contact import ContactSubmission
from app.schemas.contact import ContactReceivedResponse, ContactRequest

router = APIRouter(prefix="/contact", tags=["contact"])


@router.post(
    "",
    response_model=ContactReceivedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a contact enquiry",
)
async def submit_contact(
    payload: ContactRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ContactReceivedResponse:
    session.add(
        ContactSubmission(
            name=payload.name,
            email=str(payload.email),
            phone=payload.phone,
            subject=payload.subject,
            message=payload.message,
        )
    )
    await session.commit()
    return ContactReceivedResponse()
