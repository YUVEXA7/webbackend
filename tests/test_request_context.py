"""Request correlation and logging tests."""

from __future__ import annotations

import json
import logging
import re
import sys

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import JsonFormatter, configure_logging


def test_valid_incoming_request_id_is_preserved(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "client.req-123"})

    assert response.headers["x-request-id"] == "client.req-123"


def test_invalid_incoming_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "invalid id with spaces"})

    assert response.headers["x-request-id"] != "invalid id with spaces"
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["x-request-id"])


def test_missing_request_id_is_generated_and_matches_error_body(client: TestClient) -> None:
    response = client.get("/missing")

    request_id = response.headers["x-request-id"]
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    assert response.json()["error"]["request_id"] == request_id


def test_json_formatter_emits_structured_fields() -> None:
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request.completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    record.status_code = 200
    record.duration_ms = 1.25

    payload = json.loads(JsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert payload["message"] == "request.completed"
    assert payload["request_id"] == "req-123"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 1.25
    assert "timestamp" in payload


def test_json_formatter_includes_exception_text() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="app.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="unhandled_exception",
        args=(),
        exc_info=exc_info,
    )

    payload = json.loads(JsonFormatter().format(record))

    assert "ValueError: boom" in payload["exception"]


def test_configure_logging_replaces_previous_yuvexa_handler() -> None:
    settings = Settings(_env_file=None, app_env="test", log_level="WARNING")

    configure_logging(settings)
    configure_logging(settings)

    root_logger = logging.getLogger()
    yuvexa_handlers = [
        handler for handler in root_logger.handlers if getattr(handler, "_yuvexa_handler", False)
    ]
    assert len(yuvexa_handlers) == 1
    assert isinstance(yuvexa_handlers[0].formatter, JsonFormatter)
