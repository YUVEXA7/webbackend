"""Database readiness helper tests."""

from __future__ import annotations

from typing import Any

import pytest

from app.db import session as db_session
from app.db.session import Database


class FakeConnection:
    def __init__(self, *, fail: bool) -> None:
        self.fail = fail
        self.statements: list[str] = []

    async def __aenter__(self) -> FakeConnection:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def execute(self, statement: Any) -> None:
        if self.fail:
            raise RuntimeError("database unavailable")
        self.statements.append(str(statement))


class FakeEngine:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.connections: list[FakeConnection] = []
        self.disposed = False

    def connect(self) -> FakeConnection:
        connection = FakeConnection(fail=self.fail)
        self.connections.append(connection)
        return connection

    async def dispose(self) -> None:
        self.disposed = True


async def test_unconfigured_database_ping_returns_false() -> None:
    database = Database(None)

    assert database.configured is False
    assert await database.ping() is False
    await database.dispose()


async def test_configured_database_ping_runs_select_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = FakeEngine()
    monkeypatch.setattr(db_session, "create_async_engine", lambda *args, **kwargs: engine)

    database = Database("postgresql+asyncpg://user:pass@localhost:5432/db")
    assert database.configured is True
    assert await database.ping() is True
    assert engine.connections[0].statements == ["SELECT 1"]

    await database.dispose()
    assert engine.disposed is True


async def test_database_ping_failure_returns_false(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FakeEngine(fail=True)
    monkeypatch.setattr(db_session, "create_async_engine", lambda *args, **kwargs: engine)

    database = Database("postgresql+asyncpg://user:pass@localhost:5432/db")

    assert await database.ping() is False
    await database.dispose()
