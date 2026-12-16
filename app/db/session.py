"""Async database engine and readiness checks."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

logger = logging.getLogger("app.db")


class Database:
    """Owns the SQLAlchemy async engine for the lifetime of the app."""

    def __init__(self, url: str | None, *, ping_timeout: float = 3.0) -> None:
        self._ping_timeout = ping_timeout
        self._engine: AsyncEngine | None = (
            create_async_engine(url, pool_pre_ping=True) if url else None
        )

    @property
    def configured(self) -> bool:
        return self._engine is not None

    async def ping(self) -> bool:
        if self._engine is None:
            return False

        try:
            async with asyncio.timeout(self._ping_timeout):
                async with self._engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
        except Exception as exc:
            logger.warning(
                "database.ping_failed",
                extra={"error_type": type(exc).__name__},
            )
            return False
        return True

    async def dispose(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()
