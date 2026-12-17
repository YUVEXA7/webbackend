"""Settings validation tests."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.core.config import Settings

_ENV_KEYS = (
    "APP_NAME",
    "APP_ENV",
    "APP_VERSION",
    "LOG_LEVEL",
    "DATABASE_URL",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_JWT_SECRET",
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
    "BUNNY_STREAM_LIBRARY_ID",
    "BUNNY_STREAM_API_KEY",
    "BUNNY_STREAM_TOKEN_AUTH_KEY",
    "CORS_ORIGINS",
    "ALLOWED_VIDEO_ORIGINS",
    "REDIS_URL",
    "SENTRY_DSN",
    "DB_HEALTH_TIMEOUT_SECONDS",
)


@pytest.fixture(autouse=True)
def _clean_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def _production_settings_kwargs() -> dict[str, object]:
    return {
        "app_env": "production",
        "database_url": "postgresql+asyncpg://user:pass@db.example.com:5432/postgres",
        "supabase_url": "https://project.supabase.co/",
        "supabase_service_role_key": "service-role-placeholder",
        "razorpay_key_id": "rzp_test_placeholder",
        "razorpay_key_secret": "razorpay-secret-placeholder",
        "razorpay_webhook_secret": "razorpay-webhook-placeholder",
        "bunny_stream_library_id": "library-placeholder",
        "bunny_stream_api_key": "bunny-api-placeholder",
        "bunny_stream_token_auth_key": "bunny-token-placeholder",
        "cors_origins": ["https://app.example.com/"],
    }


def test_development_defaults_allow_missing_external_services() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.database_url is None
    assert settings.cors_origins == []
    assert settings.allowed_video_origins == []
    assert settings.db_health_timeout_seconds == 3.0


def test_environment_values_are_parsed_and_normalized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "   ")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "  local-secret  ")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173, https://app.example.com/",
    )
    monkeypatch.setenv(
        "ALLOWED_VIDEO_ORIGINS",
        json.dumps(["https://video.example.com"]),
    )
    monkeypatch.setenv("DB_HEALTH_TIMEOUT_SECONDS", "5")

    settings = Settings(_env_file=None)

    assert settings.log_level == "DEBUG"
    assert settings.supabase_service_role_key is None
    assert settings.supabase_jwt_secret == "local-secret"
    assert settings.cors_origins == [
        "http://localhost:5173",
        "https://app.example.com",
    ]
    assert settings.allowed_video_origins == ["https://video.example.com"]
    assert settings.db_health_timeout_seconds == 5.0


def test_database_url_requires_asyncpg_scheme() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg://"):
        Settings(_env_file=None, database_url="postgresql://localhost/db")


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://example.com/path",
        "ftp://example.com",
        "https://user:pass@example.com",
    ],
)
def test_invalid_cors_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValidationError, match="Invalid origin"):
        Settings(_env_file=None, cors_origins=[origin])


def test_production_fails_fast_when_required_values_are_missing() -> None:
    with pytest.raises(ValidationError, match="Missing required production") as exc_info:
        Settings(_env_file=None, app_env="production")

    message = str(exc_info.value)
    assert "DATABASE_URL" in message
    assert "SUPABASE_URL" in message
    assert "SUPABASE_SERVICE_ROLE_KEY" in message
    assert "BUNNY_STREAM_TOKEN_AUTH_KEY" in message
    assert "CORS_ORIGINS" in message


def test_production_accepts_complete_settings() -> None:
    settings = Settings(_env_file=None, **_production_settings_kwargs())

    assert settings.app_env == "production"
    assert settings.supabase_url == "https://project.supabase.co"
    assert settings.cors_origins == ["https://app.example.com"]


def test_production_rejects_http_supabase_url() -> None:
    kwargs = _production_settings_kwargs()
    kwargs["supabase_url"] = "http://project.supabase.co"

    with pytest.raises(ValidationError, match="SUPABASE_URL must use https"):
        Settings(_env_file=None, **kwargs)


def test_production_rejects_local_cors_origins() -> None:
    kwargs = _production_settings_kwargs()
    kwargs["cors_origins"] = ["http://localhost:5173"]

    with pytest.raises(ValidationError, match="local origins"):
        Settings(_env_file=None, **kwargs)


def test_production_rejects_blank_required_secret() -> None:
    kwargs = _production_settings_kwargs()
    kwargs["bunny_stream_api_key"] = ""

    with pytest.raises(ValidationError, match="BUNNY_STREAM_API_KEY"):
        Settings(_env_file=None, **kwargs)
