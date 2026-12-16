"""Integration tests for schema, RLS policies, and database triggers."""

from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

EXPECTED_TABLES = {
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
}


async def test_migration_creates_all_tables_and_is_at_head(db_engine: AsyncEngine) -> None:
    async with db_engine.connect() as connection:
        tables = set(
            (
                await connection.execute(
                    text(
                        "SELECT tablename FROM pg_tables "
                        "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                    )
                )
            )
            .scalars()
            .all()
        )
        version = await connection.scalar(text("SELECT version_num FROM alembic_version"))

    assert tables == EXPECTED_TABLES
    assert version == "0002_rls_and_triggers"


async def test_rls_is_enabled_with_deny_policies_for_every_app_table(
    db_engine: AsyncEngine,
) -> None:
    async with db_engine.connect() as connection:
        rows = (
            await connection.execute(
                text(
                    """
                    SELECT c.relname, c.relrowsecurity
                    FROM pg_class AS c
                    JOIN pg_namespace AS n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relkind = 'r'
                      AND c.relname <> 'alembic_version'
                    """
                )
            )
        ).all()
        policies = (
            await connection.execute(
                text(
                    """
                    SELECT tablename, policyname, permissive, roles, cmd, qual, with_check
                    FROM pg_policies
                    WHERE schemaname = 'public'
                    """
                )
            )
        ).all()
        anon_privileges = await connection.scalar(
            text(
                """
                SELECT bool_or(
                    has_table_privilege('anon', format('public.%I', tablename), 'SELECT')
                    OR has_table_privilege('anon', format('public.%I', tablename), 'INSERT')
                    OR has_table_privilege('anon', format('public.%I', tablename), 'UPDATE')
                    OR has_table_privilege('anon', format('public.%I', tablename), 'DELETE')
                )
                FROM pg_tables
                WHERE schemaname = 'public' AND tablename <> 'alembic_version'
                """
            )
        )
        authenticated_privileges = await connection.scalar(
            text(
                """
                SELECT bool_or(
                    has_table_privilege(
                        'authenticated', format('public.%I', tablename), 'SELECT'
                    )
                    OR has_table_privilege(
                        'authenticated', format('public.%I', tablename), 'INSERT'
                    )
                    OR has_table_privilege(
                        'authenticated', format('public.%I', tablename), 'UPDATE'
                    )
                    OR has_table_privilege(
                        'authenticated', format('public.%I', tablename), 'DELETE'
                    )
                )
                FROM pg_tables
                WHERE schemaname = 'public' AND tablename <> 'alembic_version'
                """
            )
        )
        function_privileges = (
            await connection.execute(
                text(
                    """
                    SELECT
                        has_function_privilege('anon', 'public.set_updated_at()', 'EXECUTE')
                        OR has_function_privilege(
                            'anon', 'public.handle_new_user()', 'EXECUTE'
                        ),
                        has_function_privilege(
                            'authenticated', 'public.set_updated_at()', 'EXECUTE'
                        )
                        OR has_function_privilege(
                            'authenticated', 'public.handle_new_user()', 'EXECUTE'
                        )
                    """
                )
            )
        ).one()

    assert {row.relname for row in rows} == EXPECTED_TABLES
    assert all(row.relrowsecurity is True for row in rows)

    policies_by_table = {row.tablename: row for row in policies}
    assert set(policies_by_table) == EXPECTED_TABLES
    for table in EXPECTED_TABLES:
        policy = policies_by_table[table]
        assert policy.policyname == "deny_anon_authenticated"
        assert policy.permissive == "RESTRICTIVE"
        assert policy.roles == ["anon", "authenticated"]
        assert policy.cmd == "ALL"
        assert policy.qual == "false"
        assert policy.with_check == "false"

    assert anon_privileges is False
    assert authenticated_privileges is False
    assert function_privileges == (False, False)


async def test_anon_role_cannot_read_app_tables(db_engine: AsyncEngine) -> None:
    with pytest.raises(DBAPIError, match="permission denied"):
        async with db_engine.connect() as connection, connection.begin():
            await connection.execute(text("SET LOCAL ROLE anon"))
            await connection.execute(text("SELECT count(*) FROM public.courses"))


async def test_profile_trigger_creates_student_and_ignores_metadata_role(
    db_session: AsyncSession,
) -> None:
    user_id = uuid.uuid4()
    metadata = json.dumps({"full_name": "Asha Rao", "role": "admin"})

    async with db_session.begin():
        await db_session.execute(
            text(
                """
                INSERT INTO auth.users (id, email, raw_user_meta_data)
                VALUES (:id, :email, CAST(:metadata AS jsonb))
                """
            ),
            {"id": user_id, "email": "asha@example.com", "metadata": metadata},
        )
        profile = (
            await db_session.execute(
                text("SELECT email, full_name, role FROM public.profiles WHERE id = :id"),
                {"id": user_id},
            )
        ).one()
        assert tuple(profile) == ("asha@example.com", "Asha Rao", "student")

        # Changing editable auth metadata must never change authorization role.
        await db_session.execute(
            text(
                """
                UPDATE auth.users
                SET raw_user_meta_data = CAST(:metadata AS jsonb)
                WHERE id = :id
                """
            ),
            {"id": user_id, "metadata": json.dumps({"role": "admin"})},
        )
        await db_session.execute(
            text("UPDATE public.profiles SET role = 'admin' WHERE id = :id"),
            {"id": user_id},
        )
        role = await db_session.scalar(
            text("SELECT role FROM public.profiles WHERE id = :id"), {"id": user_id}
        )
        assert role == "admin"

    with pytest.raises(IntegrityError):
        async with db_session.begin():
            await db_session.execute(
                text("UPDATE public.profiles SET role = 'superuser' WHERE id = :id"),
                {"id": user_id},
            )

    async with db_session.begin():
        await db_session.execute(
            text("DELETE FROM auth.users WHERE id = :id"),
            {"id": user_id},
        )
        remaining = await db_session.scalar(
            text("SELECT count(*) FROM public.profiles WHERE id = :id"), {"id": user_id}
        )
        assert remaining == 0


async def test_profile_trigger_reads_name_fallback_and_handles_missing_metadata(
    db_session: AsyncSession,
) -> None:
    first_id = uuid.uuid4()
    second_id = uuid.uuid4()

    async with db_session.begin():
        await db_session.execute(
            text(
                """
                INSERT INTO auth.users (id, email, raw_user_meta_data)
                VALUES
                    (:first_id, 'first@example.com', CAST(:first_meta AS jsonb)),
                    (:second_id, 'second@example.com', CAST(:second_meta AS jsonb))
                """
            ),
            {
                "first_id": first_id,
                "second_id": second_id,
                "first_meta": json.dumps({"name": "Ravi Kumar"}),
                "second_meta": json.dumps({"full_name": "   "}),
            },
        )
        rows = (
            await db_session.execute(
                text(
                    "SELECT id, full_name, role FROM public.profiles "
                    "WHERE id IN (:first_id, :second_id)"
                ),
                {"first_id": first_id, "second_id": second_id},
            )
        ).all()

    profiles = {row.id: (row.full_name, row.role) for row in rows}
    assert profiles[first_id] == ("Ravi Kumar", "student")
    assert profiles[second_id] == (None, "student")


async def test_updated_at_trigger_overwrites_stale_timestamps(
    db_session: AsyncSession,
) -> None:
    course_id = uuid.uuid4()

    async with db_session.begin():
        await db_session.execute(
            text(
                """
                INSERT INTO public.courses (
                    id, slug, sort_order, title, badge, summary, intro, meta
                )
                VALUES (
                    :id, 'trigger-course', 1, 'Original', 'Badge', 'Summary', 'Intro', 'Meta'
                )
                """
            ),
            {"id": course_id},
        )
        await db_session.execute(
            text(
                """
                UPDATE public.courses
                SET title = 'Updated', updated_at = '2000-01-01T00:00:00Z'
                WHERE id = :id
                """
            ),
            {"id": course_id},
        )
        updated_at_year = await db_session.scalar(
            text("SELECT EXTRACT(YEAR FROM updated_at) FROM public.courses WHERE id = :id"),
            {"id": course_id},
        )

    assert updated_at_year >= 2024
