"""Integration tests for the public contact endpoint."""

from __future__ import annotations

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


async def test_contact_submission_is_stored(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
) -> None:
    response = await api_client.post(
        "/api/v1/contact",
        json={
            "name": "  Asha Rao  ",
            "email": "  asha@example.com  ",
            "phone": "  +91 9876543210  ",
            "subject": "  Course enquiry  ",
            "message": "  Please share the embedded systems syllabus.  ",
        },
    )

    assert response.status_code == 201
    assert response.json() == {"status": "received"}

    async with db_engine.connect() as connection:
        row = (
            await connection.execute(
                text(
                    """
                    SELECT name, email, phone, subject, message, status
                    FROM public.contact_submissions
                    """
                )
            )
        ).one()
    assert tuple(row) == (
        "Asha Rao",
        "asha@example.com",
        "+91 9876543210",
        "Course enquiry",
        "Please share the embedded systems syllabus.",
        "new",
    )


async def test_contact_rejects_invalid_payload_with_envelope(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
) -> None:
    response = await api_client.post(
        "/api/v1/contact",
        json={
            "name": "Asha",
            "email": "not-an-email",
            "message": "Hello",
        },
    )

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["request_id"] == response.headers["x-request-id"]

    async with db_engine.connect() as connection:
        count = await connection.scalar(text("SELECT count(*) FROM public.contact_submissions"))
    assert count == 0
