"""Shared pytest fixtures."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

TEST_SUPABASE_URL = "http://auth.test"
TEST_SUPABASE_JWT_SECRET = "yuvexa-test-jwt-secret-at-least-32-bytes-long"


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        log_level="WARNING",
        database_url=None,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture
def app(test_settings: Settings) -> FastAPI:
    return create_app(test_settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def supabase_url() -> str:
    return TEST_SUPABASE_URL


@pytest.fixture
def jwt_secret() -> str:
    return TEST_SUPABASE_JWT_SECRET


@pytest.fixture
def make_access_token(
    supabase_url: str,
    jwt_secret: str,
) -> Callable[..., str]:
    def _make_token(
        *,
        subject: str | uuid.UUID | None = None,
        secret: str | None = None,
        algorithm: str = "HS256",
        headers: dict[str, Any] | None = None,
        **overrides: object,
    ) -> str:
        now = int(time.time())
        payload: dict[str, object] = {
            "iss": f"{supabase_url}/auth/v1",
            "aud": "authenticated",
            "sub": str(subject or uuid.uuid4()),
            "iat": now,
            "exp": now + 3600,
            "role": "authenticated",
            "email": "student@example.com",
        }
        payload.update(overrides)
        return jwt.encode(
            payload,
            secret or jwt_secret,
            algorithm=algorithm,
            headers=headers,
        )

    return _make_token
