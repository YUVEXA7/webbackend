"""Fixtures for PostgreSQL integration tests.

Set ``TEST_DATABASE_URL`` to a disposable database whose name ends in ``_test``
(for example ``postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/yuvexa_test``).
The session fixture resets the ``public`` and ``auth`` schemas in that database
and applies every Alembic migration.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.main import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"

APP_TABLES = (
    "profiles",
    "courses",
    "modules",
    "enrollments",
    "module_progress",
    "orders",
    "payments",
    "payment_events",
    "refunds",
    "contact_submissions",
    "audit_logs",
)

_PREPARE_STATEMENTS = (
    "DROP SCHEMA IF EXISTS public CASCADE",
    "DROP SCHEMA IF EXISTS auth CASCADE",
    "CREATE SCHEMA public",
    "CREATE SCHEMA auth",
    """
    CREATE TABLE auth.users (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        email text,
        raw_user_meta_data jsonb DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    DO $migration$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            CREATE ROLE anon NOLOGIN;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            CREATE ROLE authenticated NOLOGIN;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
            CREATE ROLE service_role NOLOGIN BYPASSRLS;
        END IF;
    END
    $migration$;
    """,
    "GRANT USAGE ON SCHEMA public TO anon, authenticated",
    "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO anon, authenticated",
    ("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON FUNCTIONS TO anon, authenticated"),
)

_TRUNCATE_STATEMENT = (
    "TRUNCATE TABLE "
    + ", ".join(["auth.users", *(f"public.{table}" for table in APP_TABLES)])
    + " RESTART IDENTITY CASCADE"
)


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; skipping PostgreSQL integration tests.")

    parsed = make_url(url)
    if parsed.drivername != "postgresql+asyncpg":
        pytest.fail("TEST_DATABASE_URL must use the postgresql+asyncpg:// scheme.")
    if not (parsed.database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL database name must end with '_test' for safety.")
    return url


async def _prepare_database(url: str) -> None:
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            for statement in _PREPARE_STATEMENTS:
                await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session")
def migrated_database(test_database_url: str) -> str:
    import asyncio

    previous = {key: os.environ.get(key) for key in ("DATABASE_URL", "APP_ENV")}
    os.environ["DATABASE_URL"] = test_database_url
    os.environ["APP_ENV"] = "test"
    try:
        asyncio.run(_prepare_database(test_database_url))
        config = Config(str(ALEMBIC_INI))
        config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
        command.upgrade(config, "head")
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return test_database_url


@pytest.fixture(autouse=True)
async def db_engine(migrated_database: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(migrated_database)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(_TRUNCATE_STATEMENT))
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest.fixture
def api_app(
    migrated_database: str,
    supabase_url: str,
    jwt_secret: str,
) -> FastAPI:
    settings = Settings(
        _env_file=None,
        app_env="test",
        log_level="WARNING",
        database_url=migrated_database,
        supabase_url=supabase_url,
        supabase_jwt_secret=jwt_secret,
        cors_origins=[],
    )
    return create_app(settings)


@pytest.fixture
async def api_client(api_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with api_app.router.lifespan_context(api_app):
        transport = httpx.ASGITransport(app=api_app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            yield client
