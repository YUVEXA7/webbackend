"""Enable row level security and add database triggers.

Revision ID: 0002_rls_and_triggers
Revises: 0001_initial_schema
Create Date: 2026-12-16
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002_rls_and_triggers"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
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

_UPDATED_AT_TABLES = (
    "profiles",
    "courses",
    "modules",
    "enrollments",
    "module_progress",
    "orders",
    "payments",
    "refunds",
    "contact_submissions",
)


def _updated_at_trigger_name(table: str) -> str:
    return f"trg_{table}_set_updated_at"


def upgrade() -> None:
    # Keep updated_at accurate for updates made outside the ORM as well.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.set_updated_at()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = ''
        AS $function$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $function$;
        """
    )
    for table in _UPDATED_AT_TABLES:
        trigger = _updated_at_trigger_name(table)
        op.execute(
            f"CREATE TRIGGER {trigger} "
            f"BEFORE UPDATE ON public.{table} "
            f"FOR EACH ROW EXECUTE FUNCTION public.set_updated_at()"
        )

    # Backend-only tables: enable RLS everywhere and explicitly deny anon and
    # authenticated roles. The API connects as the table owner/service role,
    # which bypasses RLS; the browser never queries these tables directly.
    for table in _TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"""
            DO $migration$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
                   AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    EXECUTE 'REVOKE ALL PRIVILEGES ON TABLE public.{table} '
                            'FROM anon, authenticated';
                    EXECUTE 'CREATE POLICY deny_anon_authenticated '
                            'ON public.{table} AS RESTRICTIVE FOR ALL '
                            'TO anon, authenticated '
                            'USING (false) WITH CHECK (false)';
                END IF;
            END
            $migration$;
            """
        )

    # Create a student profile for every new Supabase Auth user. Role is
    # hard-coded here and never copied from user-editable metadata.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.handle_new_user()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = ''
        AS $function$
        BEGIN
            INSERT INTO public.profiles (id, email, full_name, role)
            VALUES (
                NEW.id,
                NEW.email,
                NULLIF(
                    btrim(
                        COALESCE(
                            NEW.raw_user_meta_data ->> 'full_name',
                            NEW.raw_user_meta_data ->> 'name'
                        )
                    ),
                    ''
                ),
                'student'
            )
            ON CONFLICT (id) DO NOTHING;
            RETURN NEW;
        END;
        $function$;
        """
    )

    op.execute(
        """
        DO $migration$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
               AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                EXECUTE 'REVOKE ALL ON FUNCTION public.set_updated_at() '
                        'FROM PUBLIC, anon, authenticated';
                EXECUTE 'REVOKE ALL ON FUNCTION public.handle_new_user() '
                        'FROM PUBLIC, anon, authenticated';
            ELSE
                EXECUTE 'REVOKE ALL ON FUNCTION public.set_updated_at() FROM PUBLIC';
                EXECUTE 'REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC';
            END IF;
        END
        $migration$;
        """
    )

    # Link profiles to Supabase Auth when the auth schema exists (Supabase
    # local/hosted). Plain PostgreSQL test databases skip this block.
    op.execute(
        """
        DO $migration$
        BEGIN
            IF to_regclass('auth.users') IS NOT NULL THEN
                EXECUTE $backfill$
                    INSERT INTO public.profiles (id, email, full_name, role)
                    SELECT
                        u.id,
                        u.email,
                        NULLIF(
                            btrim(
                                COALESCE(
                                    u.raw_user_meta_data ->> 'full_name',
                                    u.raw_user_meta_data ->> 'name'
                                )
                            ),
                            ''
                        ),
                        'student'
                    FROM auth.users AS u
                    ON CONFLICT (id) DO NOTHING
                $backfill$;

                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'fk_profiles_id_auth_users'
                      AND conrelid = 'public.profiles'::regclass
                ) THEN
                    EXECUTE $fk$
                        ALTER TABLE public.profiles
                        ADD CONSTRAINT fk_profiles_id_auth_users
                        FOREIGN KEY (id) REFERENCES auth.users (id)
                        ON DELETE CASCADE
                    $fk$;
                END IF;

                EXECUTE 'DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users';
                EXECUTE 'CREATE TRIGGER on_auth_user_created '
                        'AFTER INSERT ON auth.users '
                        'FOR EACH ROW EXECUTE FUNCTION public.handle_new_user()';
            END IF;
        END
        $migration$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $migration$
        BEGIN
            IF to_regclass('auth.users') IS NOT NULL THEN
                EXECUTE 'DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'fk_profiles_id_auth_users'
                  AND conrelid = 'public.profiles'::regclass
            ) THEN
                EXECUTE 'ALTER TABLE public.profiles '
                        'DROP CONSTRAINT fk_profiles_id_auth_users';
            END IF;
        END
        $migration$;
        """
    )
    op.execute("DROP FUNCTION IF EXISTS public.handle_new_user()")

    for table in _TABLES:
        op.execute(f"DROP POLICY IF EXISTS deny_anon_authenticated ON public.{table}")
        op.execute(f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")

    for table in _UPDATED_AT_TABLES:
        trigger = _updated_at_trigger_name(table)
        op.execute(f"DROP TRIGGER IF EXISTS {trigger} ON public.{table}")
    op.execute("DROP FUNCTION IF EXISTS public.set_updated_at()")
