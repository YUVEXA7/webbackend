# Yuvexa Web Backend

Production API for the Yuvexa website and student studio.

> **Status: Phase 0 and Phase 1 implemented.** The FastAPI foundation, health
> probes, settings validation, error envelope, CORS, structured logging, tests,
> Docker image, and CI are in place. Phase 1 adds the PostgreSQL schema managed
> by Alembic, row level security, profile/updated-at triggers, and an idempotent
> seed for the six existing courses. Course prices remain unset (`NULL`).
> Auth, catalog, enrollment, Bunny Stream playback, payments, and admin APIs are
> planned for later phases.

## Workspace

This repository is the `backend/` half of a two-repository workspace:

```text
yuvexa/
├── website/   # React/Vite frontend (separate Git repository)
├── backend/   # this repository
└── VIDEO_AND_BACKEND_ARCHITECTURE.md  # workspace note, not tracked in either repo
```

The repositories keep separate Git histories. Run Git commands inside the
relevant folder. The workspace root is not a Git repository.

Frontend work is paused while the backend is built.

## Stack

| Layer | Choice |
| --- | --- |
| API | FastAPI (Python 3.12) |
| Database | Supabase Postgres |
| Auth | Supabase Auth (JWT verified via JWKS in Phase 2) |
| Non-video file storage | Supabase Storage (private buckets) |
| Course video | Bunny Stream (1080p master, adaptive HLS, token auth) |
| ORM and migrations | SQLAlchemy 2 async + Alembic |
| Payments | Razorpay (Orders, Checkout, webhooks, refunds) |
| HTTP client | httpx |
| Validation | Pydantic v2 / pydantic-settings |
| Tests and quality | pytest (unit + PostgreSQL integration), ruff, Postman/Newman |
| Deployment | Railway + hosted Supabase (Mumbai) |

## Scope

The backend owns:

- Public course catalog and course detail
- Student profile and enrollment state
- Module progress and enrollment-checked Bunny Stream playback tokens
- Razorpay order creation, payment verification, webhooks, and refunds
- Admin operations for courses, prices, enrollments, and refunds
- Contact and enquiry submissions
- Audit logging for payment and admin actions

Supabase owns identity, Postgres, and non-video file storage. Passwords never
reach this service; the API verifies Supabase JWTs. Course videos are hosted
on Bunny Stream, not Supabase Storage or YouTube.

## Project layout

```text
backend/
├── alembic/
│   ├── env.py                    # async migrations using DATABASE_URL
│   └── versions/
│       ├── 0001_initial_schema.py
│       └── 0002_rls_and_triggers.py
├── alembic.ini
├── app/
│   ├── api/
│   │   ├── routes/health.py      # /health/live, /health/ready
│   │   └── v1/router.py          # /api/v1 base router for later phases
│   ├── core/
│   │   ├── config.py             # pydantic-settings configuration
│   │   ├── errors.py             # AppError + consistent error envelope
│   │   ├── logging.py            # structured JSON logging
│   │   └── middleware.py         # request IDs, request logs, 500 safety net
│   ├── db/
│   │   ├── base.py               # declarative Base, naming conventions, mixins
│   │   ├── session.py            # async engine + readiness ping
│   │   ├── seed.py               # idempotent catalog seed CLI
│   │   └── seed_data.py          # six-course canonical catalog data
│   ├── models/                   # SQLAlchemy models for all 11 app tables
│   ├── schemas/health.py
│   └── main.py                   # create_app() factory and `app` entrypoint
├── postman/                      # base collection + local environment template
├── supabase/config.jsonc         # local Supabase stack configuration
├── tests/
│   ├── test_*.py                 # unit tests (no external services required)
│   └── integration/              # PostgreSQL migration/RLS/constraint/seed tests
├── .env.example
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt
```

## Local development

Requires Python 3.12 and Docker (for the local Supabase stack).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env

# Start local Supabase (Postgres on 54322, Auth/API on 54321, Studio on 54323).
npx supabase@latest start

# Create/upgrade the application schema and seed the six courses.
alembic upgrade head
python -m app.db.seed

# Run the API.
uvicorn app.main:app --reload --port 8000
```

The first `supabase start` downloads the local Supabase images. The repository
keeps Supabase CLI migrations and seeds disabled in `supabase/config.jsonc`;
Alembic and `python -m app.db.seed` own those steps. `.env.example` already
points `DATABASE_URL` at the local Supabase Postgres port with the asyncpg
scheme.

Check the running API:

```bash
curl http://localhost:8000/health/live
curl -i http://localhost:8000/health/ready
```

With the database configured and reachable, `/health/ready` returns `200` and
`{"status":"ok","checks":{"database":"ok"}}`. Without a reachable database it
returns `503` with the standard error envelope. Interactive docs are at
`http://localhost:8000/docs` during development.

To use a plain PostgreSQL 16/17 instance instead of Supabase, point
`DATABASE_URL` at it and run the same Alembic and seed commands. The
Supabase-specific `auth.users` FK and signup trigger are applied only when an
`auth.users` table exists; RLS is still enabled on every app table.

`.env` is gitignored. Never commit real secrets.

## Database schema

All application tables live in `public` and are created by Alembic revision
`0001_initial_schema`; revision `0002_rls_and_triggers` adds security and
triggers.

| Table | Purpose |
| --- | --- |
| `profiles` | Student/admin profile linked to Supabase `auth.users`; `role` is the only authorization source |
| `courses` | Catalog content, ordering, publication flag, nullable `price_paise` |
| `modules` | Ordered course modules with nullable Bunny Stream metadata (`video_provider`, `video_asset_id`, `video_status`, `duration_seconds`) |
| `enrollments` | One active/revoked access grant per student per course |
| `module_progress` | Per-enrollment module completion row |
| `orders` | Purchase intent, amount snapshot, Razorpay order id |
| `payments` | Verified Razorpay payment records |
| `payment_events` | Idempotently stored webhook events keyed by Razorpay event id |
| `refunds` | Razorpay refund records and processing state |
| `contact_submissions` | Public website enquiries |
| `audit_logs` | Immutable admin/payment action history |

Key database rules:

- `courses.price_paise` is nullable, but if set must be positive. Seeded courses
  have `price_paise = NULL`; checkout will refuse them with `409 price_not_set`
  until authoritative prices are supplied.
- A module can reference Bunny only as a complete provider/asset pair, asset ids
  are unique, and `video_status = 'ready'` requires an asset id.
- `enrollments` are unique per `(user_id, course_id)`; revoked state requires
  `revoked_at`, active state forbids revocation fields.
- Razorpay payment, order, refund, and webhook event ids are unique; repeated
  webhook deliveries cannot create duplicate `payment_events`.
- Paid orders require `paid_at`; processed refunds require `processed_at`.
- JSONB array/object shape checks protect catalog and audit payloads.

### Row level security and triggers

- **RLS is enabled on all 11 application tables.** When Supabase roles `anon`
  and `authenticated` exist, their table privileges are revoked and an explicit
  `RESTRICTIVE` policy (`deny_anon_authenticated`, `USING (false)`,
  `WITH CHECK (false)`) is added. The FastAPI backend connects server-side with
  database credentials (table owner/service role); the browser never reads or
  writes app tables directly.
- **`updated_at` trigger:** `set_updated_at()` refreshes `updated_at` on update
  for all mutable tables, including updates made outside the ORM.
- **Profile trigger:** when Supabase's `auth.users` table exists, an insert
  trigger creates a `public.profiles` row with `role = 'student'` and extracts
  `full_name` (or `name`) from `raw_user_meta_data`. User metadata is never used
  for authorization. Existing auth users are backfilled during migration, and
  `profiles.id` cascades when the auth user is deleted.

Both trigger functions are `SECURITY DEFINER`/controlled and have `EXECUTE`
revoked from `PUBLIC`, `anon`, and `authenticated`.

## Migrations

Alembic reads `DATABASE_URL` from the environment or `.env` (via application
settings), not from `alembic.ini`, so credentials are never stored in the repo.

```bash
alembic upgrade head
alembic current
alembic check          # verify models and migrations are in sync
alembic downgrade -1   # roll back one revision
```

Migrations are not run automatically when the API starts. Run
`alembic upgrade head` as a deployment/release step before starting a new API
version, then run the seed when the catalog needs to be created or refreshed.

## Catalog seed

```bash
python -m app.db.seed
```

The seed contains the six current courses (52 modules total) mirrored from the
website catalog. It is idempotent:

- missing courses/modules are created as published with `price_paise = NULL`
  and modules in `video_status = 'pending'`;
- existing course descriptive fields are refreshed from the canonical seed;
- module titles are matched by `(course_id, position)`;
- existing `price_paise`, course/module `is_published`, and module video
  metadata are never overwritten;
- extra records are never deleted.

The seed never invents fees or amounts.

## Configuration

Copy `.env.example` to `.env` locally. Production fails fast at startup if
required values are missing, if `SUPABASE_URL` is not HTTPS, or if
`CORS_ORIGINS` contains local origins.

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | `development`, `test`, `staging`, or `production` |
| `APP_NAME`, `APP_VERSION` | Service metadata returned by `/health/live` |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `DATABASE_URL` | `postgresql+asyncpg://...` connection string (local Supabase default port `54322`) |
| `SUPABASE_URL` | Supabase project/local API URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Server-only Supabase admin key (never expose to browser) |
| `RAZORPAY_KEY_ID` | Razorpay key ID (server-side use) |
| `RAZORPAY_KEY_SECRET` | Razorpay key secret (server-only) |
| `RAZORPAY_WEBHOOK_SECRET` | Razorpay webhook signing secret (server-only) |
| `BUNNY_STREAM_LIBRARY_ID` | Bunny Stream library ID |
| `BUNNY_STREAM_API_KEY` | Bunny Stream management API key (server-only) |
| `BUNNY_STREAM_TOKEN_AUTH_KEY` | Bunny Stream playback-token signing key (server-only) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `ALLOWED_VIDEO_ORIGINS` | Origins allowed for later Bunny playback tokens |
| `REDIS_URL` | Optional; later rate limiting |
| `SENTRY_DSN` | Optional; later error reporting |
| `DB_HEALTH_TIMEOUT_SECONDS` | Readiness ping timeout, default `3` (max `30`) |

Production requires: `DATABASE_URL`, `SUPABASE_URL`,
`SUPABASE_SERVICE_ROLE_KEY`, all three `RAZORPAY_*` values, all three
`BUNNY_STREAM_*` values, and a non-local `CORS_ORIGINS`.

## Tests and quality

```bash
ruff check .
ruff format --check .
pytest                         # unit tests; integration tests are skipped
```

To run the PostgreSQL integration suite, use a disposable database whose name
ends in `_test` (the fixture resets its `public` and `auth` schemas and creates
minimal Supabase-like roles/auth schema):

```bash
docker run --rm -d --name yuvexa-pg-test \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=yuvexa_test \
  -p 55432:5432 postgres:16-alpine

TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:55432/yuvexa_test \
  pytest

# Optional: verify ORM metadata against the migrated test database.
APP_ENV=test \
DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:55432/yuvexa_test \
  alembic check
```

Integration tests cover migration creation, RLS/policies and role privileges,
the profile and `updated_at` triggers, constraint failures, and seed
idempotency (including preservation of prices, publication flags, and video
metadata).

### Postman / Newman

Start the API locally, then run the base collection:

```bash
npx newman run postman/Yuvexa-Web-Backend.postman_collection.json \
  -e postman/Yuvexa-Web-Backend.local.postman_environment.json
```

The local environment template contains no secrets. The readiness request
accepts either `200` (database up) or `503` (database not configured locally)
and checks that the response follows the error envelope when unavailable.

## Docker

```bash
docker build -t yuvexa-web-backend .
docker run --rm -p 8000:8000 --env-file .env yuvexa-web-backend
```

The multi-stage image includes `alembic.ini` and `alembic/` so a deployment can
run a release command such as `alembic upgrade head` before starting the web
process. The image runs as a non-root `app` user and has a healthcheck against
`/health/live`. Uvicorn listens on `$PORT` (default `8000`).

## CI

`.github/workflows/ci.yml` runs on pushes to `main` and pull requests:

- `ruff check .`
- `ruff format --check .`
- `pytest` against a PostgreSQL 16 service, including integration tests
- `alembic check` against the migrated CI database
- Docker image build (not pushed)

## Phase 0 API behavior (still current)

Implemented endpoints:

```text
GET    /health/live
GET    /health/ready
```

- `GET /health/live` → `200` with `status`, `service`, and `version`.
- `GET /health/ready` → runs `SELECT 1` with a bounded timeout; `200` with
  `{"status": "ok", "checks": {"database": "ok"}}` or `503` when the database is
  not configured/unavailable.
- Every response carries an `X-Request-ID` header. A valid incoming
  `X-Request-ID` (`[A-Za-z0-9._-]{1,128}`) is preserved; otherwise a UUID is
  generated.
- Errors use one envelope:

  ```json
  {
    "error": {
      "code": "not_found",
      "message": "Resource not found.",
      "request_id": "…",
      "details": {}
    }
  }
  ```

  `details` is omitted when empty. Validation errors return `422` with
  sanitized field locations/messages (input values are not echoed).
- Unknown routes return `404`, wrong methods return `405`, and unhandled
  exceptions return a generic `500` without leaking exception details.
- CORS is an explicit allowlist controlled by `CORS_ORIGINS` (comma-separated
  or JSON list). Wildcards and origins with paths are rejected.
- Logs are single-line JSON with request IDs, method, path, status, and
  duration. Request bodies, query strings, and auth headers are not logged.

## Planned API surface

Implemented now:

```text
GET    /health/live
GET    /health/ready
```

Planned for later phases:

```text
GET    /api/v1/courses
GET    /api/v1/courses/{slug}

GET    /api/v1/me
PATCH  /api/v1/me

GET    /api/v1/me/enrollments
GET    /api/v1/me/enrollments/{course_id}/modules/{module_id}/playback
PUT    /api/v1/me/enrollments/{course_id}/modules/{module_id}

POST   /api/v1/payments/orders
POST   /api/v1/payments/verify
POST   /api/v1/webhooks/razorpay
POST   /api/v1/contact

# Admin
POST   /api/v1/admin/courses
PATCH  /api/v1/admin/courses/{course_id}
POST   /api/v1/admin/enrollments
POST   /api/v1/admin/payments/{payment_id}/refund
```

## Payment rules (later phases)

1. The API creates a local order and a Razorpay order.
2. Razorpay Checkout collects the payment.
3. Razorpay webhooks are the source of truth. The API verifies
   `X-Razorpay-Signature` against the raw request body.
4. Payment events, payments, and orders are idempotent using unique Razorpay
   ids.
5. Enrollment is granted only after a verified payment event.
6. The browser callback never grants access.
7. Refunds go through Razorpay; `refund.processed` updates access.

## Pricing

Course prices are intentionally **not set** in this repository. The current
site shows "Fee on request" and no authoritative pricing has been supplied.
Seeded courses have `price_paise = NULL`; order creation must fail with
`409 price_not_set` until a real price is configured. Do not add invented
prices.

## Next phases

- **Phase 1 (done):** local Supabase configuration, SQLAlchemy models, Alembic
  migrations, RLS, triggers, constraints, and idempotent six-course seed with
  `price_paise = null`.
- **Phase 2:** Supabase JWT verification via JWKS, profiles, public catalog,
  and contact endpoint.
- **Phase 3:** enrollments, progress, and enrollment-checked Bunny playback
  token endpoint.
- **Phase 4:** admin APIs, pricing, manual enrollment, audit logs, and
  non-video materials in Supabase Storage.
- **Phase 5:** Razorpay orders, verification, signed webhooks, refunds, and
  reconciliation.
- **Phases 6–7:** production hardening, CI/CD, staging validation, and launch.

## Repositories

- Frontend: https://github.com/YUVEXA7/website
- Backend: https://github.com/YUVEXA7/webbackend
