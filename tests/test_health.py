"""Health endpoint tests."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.health import get_database


class FakeDatabase:
    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy
        self.ping_calls = 0

    async def ping(self) -> bool:
        self.ping_calls += 1
        return self.healthy


def test_live_returns_ok(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "Yuvexa Web Backend",
        "version": "0.1.0",
    }
    assert response.headers["x-request-id"]


def test_ready_returns_503_when_database_not_configured(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body == {
        "error": {
            "code": "service_unavailable",
            "message": "Service is not ready.",
            "request_id": response.headers["x-request-id"],
            "details": {"database": "unavailable"},
        }
    }


def test_ready_returns_200_when_database_is_healthy(app: FastAPI, client: TestClient) -> None:
    fake_database = FakeDatabase(healthy=True)
    app.dependency_overrides[get_database] = lambda: fake_database

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}
    assert fake_database.ping_calls == 1


def test_ready_returns_503_when_database_ping_fails(app: FastAPI, client: TestClient) -> None:
    fake_database = FakeDatabase(healthy=False)
    app.dependency_overrides[get_database] = lambda: fake_database

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert response.json()["error"]["details"] == {"database": "unavailable"}
    assert fake_database.ping_calls == 1
