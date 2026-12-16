# Yuvexa Web Backend

Production API for the Yuvexa website and student studio.

> **Status: Phase 0 foundation implemented.** The FastAPI app, settings,
> health probes, consistent error envelope, request IDs, CORS allowlist,
> structured JSON logging, tests, Postman collection, Docker image, and CI
> workflow are in place. Database schema/Alembic, Supabase Auth verification,
> courses, enrollments, Bunny Stream playback, payments, and admin APIs are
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
| Auth | Supabase Auth (JWT verified via JWKS) |
| Non-video file storage | Supabase Storage (private buckets) |
| Course video | Bunny Stream (1080p master, adaptive HLS, token auth) |
| ORM and migrations | SQLAlchemy 2 async + Alembic |
| Payments | Razorpay (Orders, Checkout, webhooks, refunds) |
| HTTP client | httpx |
| Validation | Pydantic v2 / pydantic-settings |
| Tests and quality | pytest, ruff, Postman/Newman |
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
├── app/
│   ├── api/
│   │   ├── routes/health.py   # /health/live, /health/ready
│   │   └── v1/router.py       # /api/v1 base router for later phases
│   ├── core/
│   │   ├── config.py          # pydantic-settings configuration
│   │   ├── errors.py          # AppError + consistent error envelope
│   │   ├── logging.py         # structured JSON logging
│   │   └── middleware.py      # request IDs, request logs, 500 safety net
│   ├── db/session.py          # async SQLAlchemy engine + readiness ping
│   ├── schemas/health.py
│   └── main.py                # create_app() factory and `app` entrypoint
├── postman/                   # base collection + local environment template
├── tests/                     # pytest suite (no external services required)
├── .env.example
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt
```

## Local development

Requires Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Check the running API:

```bash
curl http://localhost:8000/health/live
curl -i http://localhost:8000/health/ready
```

`/health/ready` returns `503` until `DATABASE_URL` points to a running
Postgres/Supabase instance. Leaving `DATABASE_URL` blank makes readiness fail
immediately with the standard error envelope. Interactive docs are at
`http://localhost:8000/docs` during development.

`.env` is gitignored. Never commit real secrets.

## Phase 0 API behavior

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
- Application logs are single-line JSON with request IDs, method, path, status,
  and duration. Request bodies, query strings, and auth headers are not logged.

## Configuration

Copy `.env.example` to `.env` locally. Production fails fast at startup if
required values are missing, if `SUPABASE_URL` is not HTTPS, or if
`CORS_ORIGINS` contains local origins.

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | `development`, `test`, `staging`, or `production` |
| `APP_NAME`, `APP_VERSION` | Service metadata returned by `/health/live` |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `DATABASE_URL` | `postgresql+asyncpg://...` connection string |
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
pytest
```

The pytest suite is self-contained and requires no Postgres/Supabase instance.
It covers settings validation, health probes, error envelopes, request IDs,
CORS, JSON logging, and database ping behavior.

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

The image is multi-stage, runs as a non-root `app` user, and has a healthcheck
against `/health/live`. Uvicorn listens on `$PORT` (default `8000`).

## CI

`.github/workflows/ci.yml` runs on pushes to `main` and pull requests:

- `ruff check .`
- `ruff format --check .`
- `pytest`
- Docker image build (not pushed)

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

## Planned data model

`profiles`, `courses`, `modules`, `enrollments`, `module_progress`, `orders`,
`payments`, `payment_events`, `refunds`, `contact_submissions`, `audit_logs`.

Modules will carry Bunny Stream metadata (`video_provider`, `video_asset_id`,
`video_status`, `duration_seconds`). Supabase Storage is reserved for
non-video private materials. RLS will be enabled on every application table,
with no direct frontend table access.

## Payment rules

1. The API creates a local order and a Razorpay order.
2. Razorpay Checkout collects the payment.
3. Razorpay webhooks are the source of truth. The API verifies
   `X-Razorpay-Signature` against the raw request body.
4. Payment events, payments, and orders are idempotent.
5. Enrollment is granted only after a verified payment event.
6. The browser callback never grants access.
7. Refunds go through Razorpay; `refund.processed` updates access.

## Pricing

Course prices are intentionally **not set** in this repository. The current
site shows "Fee on request" and no authoritative pricing has been supplied.

The database will allow `price_paise` to be null. Order creation must fail with
`409 price_not_set` until a real price is configured. Do not add invented
prices.

## Next phases

1. Phase 1: local Supabase stack, SQLAlchemy models, Alembic migrations, RLS,
   and idempotent seed of the six existing courses with `price_paise = null`.
2. Phase 2: Supabase JWT verification via JWKS, profiles, public catalog, and
   contact endpoint.
3. Phase 3: enrollments, progress, and enrollment-checked Bunny playback-token
   endpoint.
4. Phase 4: admin APIs, pricing, manual enrollment, audit logs, and non-video
   materials in Supabase Storage.
5. Phase 5: Razorpay orders, verification, signed webhooks, refunds, and
   reconciliation.
6. Phases 6–7: production hardening, CI/CD, staging validation, and launch.

## Repositories

- Frontend: https://github.com/YUVEXA7/website
- Backend: https://github.com/YUVEXA7/webbackend
