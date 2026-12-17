"""FastAPI application factory and entrypoint."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.auth import SupabaseJWTVerifier
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import Database

API_V1_PREFIX = "/api/v1"
CORS_ALLOW_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = [
    "Authorization",
    "Content-Type",
    "X-Request-ID",
    "Idempotency-Key",
]

logger = logging.getLogger("app.main")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database: Database = app.state.database
        logger.info(
            "app.startup",
            extra={
                "environment": settings.app_env,
                "version": settings.app_version,
                "database_configured": database.configured,
            },
        )
        try:
            yield
        finally:
            await database.dispose()
            logger.info("app.shutdown", extra={"environment": settings.app_env})

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.database = Database(
        settings.database_url,
        ping_timeout=settings.db_health_timeout_seconds,
    )
    app.state.jwt_verifier = SupabaseJWTVerifier(
        supabase_url=settings.supabase_url,
        jwt_secret=settings.supabase_jwt_secret,
    )

    register_exception_handlers(app)

    # CORS is added after request context so it wraps all responses, including
    # errors converted by RequestContextMiddleware.
    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=CORS_ALLOW_METHODS,
            allow_headers=CORS_ALLOW_HEADERS,
            expose_headers=["X-Request-ID"],
            max_age=600,
        )

    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=API_V1_PREFIX)
    return app


app = create_app()
