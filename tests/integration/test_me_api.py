"""Integration tests for the authenticated profile API."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


async def _create_auth_user(
    db_engine: AsyncEngine,
    *,
    email: str = "student@example.com",
    full_name: str = "Asha Rao",
    role: str = "student",
) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with db_engine.begin() as connection:
        await connection.execute(
            text(
                """
                INSERT INTO auth.users (id, email, raw_user_meta_data)
                VALUES (:id, :email, CAST(:metadata AS jsonb))
                """
            ),
            {
                "id": user_id,
                "email": email,
                "metadata": json.dumps({"full_name": full_name}),
            },
        )
        if role != "student":
            await connection.execute(
                text("UPDATE public.profiles SET role = :role WHERE id = :id"),
                {"role": role, "id": user_id},
            )
    return user_id


async def test_get_me_returns_trigger_created_profile(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
    make_access_token: Callable[..., str],
) -> None:
    user_id = await _create_auth_user(db_engine, email="asha@example.com")
    token = make_access_token(subject=user_id)

    response = await api_client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(user_id)
    assert body["email"] == "asha@example.com"
    assert body["full_name"] == "Asha Rao"
    assert body["phone"] is None
    assert body["role"] == "student"
    assert body["created_at"]
    assert body["updated_at"]


async def test_role_comes_from_profile_not_token_claims(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
    make_access_token: Callable[..., str],
) -> None:
    user_id = await _create_auth_user(db_engine, role="admin")
    token = make_access_token(subject=user_id, role="student")

    response = await api_client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


async def test_patch_me_updates_only_editable_fields(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
    make_access_token: Callable[..., str],
) -> None:
    user_id = await _create_auth_user(db_engine)
    token = make_access_token(subject=user_id)
    headers = {"Authorization": f"Bearer {token}"}

    response = await api_client.patch(
        "/api/v1/me",
        headers=headers,
        json={"full_name": "  Asha R.  ", "phone": "  +91 9876543210  "},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Asha R."
    assert body["phone"] == "+91 9876543210"
    assert body["role"] == "student"
    assert body["email"] == "student@example.com"

    cleared = await api_client.patch(
        "/api/v1/me",
        headers=headers,
        json={"phone": "   "},
    )
    assert cleared.status_code == 200
    assert cleared.json()["phone"] is None
    assert cleared.json()["full_name"] == "Asha R."

    async with db_engine.connect() as connection:
        row = (
            await connection.execute(
                text("SELECT full_name, phone, role FROM public.profiles WHERE id = :id"),
                {"id": user_id},
            )
        ).one()
    assert tuple(row) == ("Asha R.", None, "student")


async def test_patch_me_rejects_role_and_email_changes(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
    make_access_token: Callable[..., str],
) -> None:
    user_id = await _create_auth_user(db_engine)
    token = make_access_token(subject=user_id)
    headers = {"Authorization": f"Bearer {token}"}

    for payload in (
        {"role": "admin"},
        {"email": "new@example.com"},
        {"id": str(uuid.uuid4())},
    ):
        response = await api_client.patch("/api/v1/me", headers=headers, json=payload)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


async def test_me_rejects_expired_token_and_missing_profile(
    api_client: httpx.AsyncClient,
    db_engine: AsyncEngine,
    make_access_token: Callable[..., str],
) -> None:
    expired = await api_client.get(
        "/api/v1/me",
        headers={"Authorization": (f"Bearer {make_access_token(exp=int(time.time()) - 10)}")},
    )
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "unauthorized"

    await _create_auth_user(db_engine)
    missing_user_id = uuid.uuid4()
    missing = await api_client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {make_access_token(subject=missing_user_id)}"},
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "profile_not_found"
