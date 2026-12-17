"""Application configuration loaded from environment variables."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "staging", "production", "test"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

_PRODUCTION_REQUIRED_FIELDS: dict[str, str] = {
    "DATABASE_URL": "database_url",
    "SUPABASE_URL": "supabase_url",
    "SUPABASE_SERVICE_ROLE_KEY": "supabase_service_role_key",
    "RAZORPAY_KEY_ID": "razorpay_key_id",
    "RAZORPAY_KEY_SECRET": "razorpay_key_secret",
    "RAZORPAY_WEBHOOK_SECRET": "razorpay_webhook_secret",
    "BUNNY_STREAM_LIBRARY_ID": "bunny_stream_library_id",
    "BUNNY_STREAM_API_KEY": "bunny_stream_api_key",
    "BUNNY_STREAM_TOKEN_AUTH_KEY": "bunny_stream_token_auth_key",
    "CORS_ORIGINS": "cors_origins",
}

_OPTIONAL_STRING_FIELDS = (
    "database_url",
    "supabase_url",
    "supabase_service_role_key",
    "supabase_jwt_secret",
    "razorpay_key_id",
    "razorpay_key_secret",
    "razorpay_webhook_secret",
    "bunny_stream_library_id",
    "bunny_stream_api_key",
    "bunny_stream_token_auth_key",
    "redis_url",
    "sentry_dsn",
)


def _parse_origin_list(value: object) -> object:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError("Origins must be a JSON list or comma-separated string.")
            return parsed
        return [item.strip() for item in stripped.split(",") if item.strip()]
    return value


class Settings(BaseSettings):
    """Runtime settings for the API.

    Development and test environments may start without external services.
    Production fails fast when required secrets/configuration are missing.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Yuvexa Web Backend"
    app_env: AppEnv = "development"
    app_version: str = "0.1.0"
    log_level: LogLevel = "INFO"

    database_url: str | None = None
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    # Optional legacy/local Supabase shared JWT secret (HS256). New Supabase
    # projects use asymmetric signing keys verified through JWKS instead.
    supabase_jwt_secret: str | None = None

    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    bunny_stream_library_id: str | None = None
    bunny_stream_api_key: str | None = None
    bunny_stream_token_auth_key: str | None = None

    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    allowed_video_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)

    redis_url: str | None = None
    sentry_dsn: str | None = None
    db_health_timeout_seconds: float = Field(default=3.0, gt=0, le=30)

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator(*_OPTIONAL_STRING_FIELDS, mode="before")
    @classmethod
    def _empty_string_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the postgresql+asyncpg:// scheme.")
        return value

    @field_validator("supabase_url")
    @classmethod
    def _validate_supabase_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("SUPABASE_URL must be a valid http(s) URL.")
        return value.rstrip("/")

    @field_validator("cors_origins", "allowed_video_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: object) -> object:
        return _parse_origin_list(value)

    @field_validator("cors_origins", "allowed_video_origins")
    @classmethod
    def _validate_origins(cls, origins: list[str]) -> list[str]:
        normalized: list[str] = []
        for origin in origins:
            if not isinstance(origin, str):
                raise ValueError("Each origin must be a string.")
            parsed = urlsplit(origin.strip())
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    f"Invalid origin {origin!r}; expected scheme://host[:port] with no path."
                )
            normalized.append(f"{parsed.scheme}://{parsed.netloc}".lower())
        return list(dict.fromkeys(normalized))

    @model_validator(mode="after")
    def _validate_production_settings(self) -> Settings:
        if self.app_env != "production":
            return self

        missing = [
            env_name
            for env_name, attribute in _PRODUCTION_REQUIRED_FIELDS.items()
            if not getattr(self, attribute)
        ]
        if missing:
            raise ValueError(
                "Missing required production environment variables: " + ", ".join(missing)
            )

        if self.supabase_url and not self.supabase_url.startswith("https://"):
            raise ValueError("SUPABASE_URL must use https in production.")

        for origin in self.cors_origins:
            hostname = urlsplit(origin).hostname
            if hostname in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("CORS_ORIGINS must not include local origins in production.")

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
