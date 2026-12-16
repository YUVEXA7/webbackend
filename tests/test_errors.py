"""Error envelope and exception handler tests."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import AppError


class Payload(BaseModel):
    count: int


@pytest.fixture
def app_with_test_routes(app: FastAPI) -> FastAPI:
    async def validate_payload(payload: Payload) -> dict[str, int]:
        return {"count": payload.count}

    async def raise_app_error() -> None:
        raise AppError(
            409,
            "price_not_set",
            "Course price is not configured.",
            details={"course_id": "course-1"},
        )

    async def raise_unhandled() -> None:
        raise RuntimeError("sensitive internal detail")

    app.add_api_route("/_test/validate", validate_payload, methods=["POST"])
    app.add_api_route("/_test/app-error", raise_app_error, methods=["GET"])
    app.add_api_route("/_test/boom", raise_unhandled, methods=["GET"])
    return app


def test_unknown_route_returns_error_envelope(
    app_with_test_routes: FastAPI, client: TestClient
) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "Resource not found.",
            "request_id": response.headers["x-request-id"],
        }
    }


def test_method_not_allowed_returns_error_envelope(client: TestClient) -> None:
    response = client.post("/health/live")

    assert response.status_code == 405
    body = response.json()
    assert body["error"]["code"] == "method_not_allowed"
    assert body["error"]["message"] == "Method not allowed."
    assert body["error"]["request_id"] == response.headers["x-request-id"]


def test_validation_error_does_not_echo_input(
    app_with_test_routes: FastAPI, client: TestClient
) -> None:
    response = client.post("/_test/validate", json={"count": "secret-input-value"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Request validation failed."
    assert body["error"]["request_id"] == response.headers["x-request-id"]
    assert body["error"]["details"]
    assert set(body["error"]["details"][0]) == {"location", "message", "type"}
    assert "secret-input-value" not in response.text


def test_app_error_returns_custom_code_and_details(
    app_with_test_routes: FastAPI, client: TestClient
) -> None:
    response = client.get("/_test/app-error")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "price_not_set",
            "message": "Course price is not configured.",
            "request_id": response.headers["x-request-id"],
            "details": {"course_id": "course-1"},
        }
    }


def test_unhandled_exception_returns_generic_500_with_security_headers(
    app_with_test_routes: FastAPI, client: TestClient
) -> None:
    response = client.get(
        "/_test/boom",
        headers={
            "Origin": "http://localhost:5173",
            "X-Request-ID": "client-request-123",
        },
    )

    assert response.status_code == 500
    assert response.headers["x-request-id"] == "client-request-123"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "Internal server error.",
            "request_id": "client-request-123",
        }
    }
    assert "sensitive internal detail" not in response.text
