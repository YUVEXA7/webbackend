"""Authentication dependency and protected-route tests without a database."""

from __future__ import annotations

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    body = response.json()
    assert body["error"]["code"] == "unauthorized"
    assert body["error"]["message"] == "Authentication is required."
    assert body["error"]["request_id"] == response.headers["x-request-id"]


def test_me_rejects_non_bearer_authorization(client: TestClient) -> None:
    response = client.get(
        "/api/v1/me",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_me_rejects_invalid_token(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            log_level="WARNING",
            supabase_url=supabase_url,
            supabase_jwt_secret=jwt_secret,
        )
    )
    token = make_access_token(secret="wrong-secret-that-is-long-enough-for-hs256")

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_me_returns_service_unavailable_when_database_not_configured(
    supabase_url: str,
    jwt_secret: str,
    make_access_token: Callable[..., str],
) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            log_level="WARNING",
            supabase_url=supabase_url,
            supabase_jwt_secret=jwt_secret,
        )
    )
    token = make_access_token()

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_auth_unavailable_when_verifier_not_configured(
    make_access_token: Callable[..., str],
) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            app_env="test",
            log_level="WARNING",
            supabase_url=None,
            supabase_jwt_secret=None,
        )
    )
    token = make_access_token()

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "auth_unavailable"
