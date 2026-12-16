"""Alembic environment using the application's async database URL."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import app.models  # noqa: F401  # Registers every table on Base.metadata.
from app.core.config import Settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Added only when Supabase's auth schema exists. The model does not depend on
# auth.users, so autogenerate must not propose dropping this database-managed FK.
_AUTH_USER_FOREIGN_KEY = "fk_profiles_id_auth_users"


def include_object(
    obj: Any,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: Any,
) -> bool:
    """Exclude Supabase-managed objects that are outside the ORM metadata."""

    if (
        reflected
        and type_ in {"foreign_key", "foreign_key_constraint"}
        and name == _AUTH_USER_FOREIGN_KEY
    ):
        return False
    return not (type_ == "table" and getattr(obj, "schema", None) not in (None, "public"))


def _database_url() -> str:
    database_url = Settings().database_url
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is required for Alembic. Set it to a "
            "postgresql+asyncpg:// connection string."
        )
    return database_url


def run_migrations_offline() -> None:
    """Emit SQL without creating an engine."""

    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations through SQLAlchemy's asyncpg engine."""

    engine = create_async_engine(_database_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
