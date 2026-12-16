# Yuvexa Web Backend

Production API for the Yuvexa website and student studio.

> **Status: foundation only.** This repository currently contains this README.
> The FastAPI scaffold, database schema, auth verification, and payment
> integration are the next step and are not implemented yet.

## Workspace

This repository is the `backend/` half of a two-repository workspace:

```text
yuvexa/
├── website/   # React/Vite frontend — https://github.com/YUVEXA7/website
└── backend/   # this repository — https://github.com/YUVEXA7/webbackend
```

The repositories keep separate Git histories. Run Git commands inside the
relevant folder. The workspace root is not a Git repository.

Frontend work is paused while the backend foundation is built.

## Planned stack

| Layer | Choice |
| --- | --- |
| API | FastAPI (Python 3.12) |
| Database | Supabase Postgres |
| Auth | Supabase Auth |
| File storage | Supabase Storage |
| ORM and migrations | SQLAlchemy 2 async + Alembic |
| Payments | Razorpay (Orders, Checkout, webhooks, refunds) |
| HTTP client | httpx |
| Validation | Pydantic v2 |
| Tests and quality | pytest, ruff |
| Deployment | Railway + hosted Supabase (Mumbai) |

## Scope

The backend will own:

- Public course catalog and course detail
- Student profile and enrollment state
- Module progress
- Razorpay order creation, payment verification, webhooks, and refunds
- Admin operations for courses, prices, enrollments, and refunds
- Contact and enquiry submissions
- Audit logging for payment and admin actions

Supabase owns identity and file storage. Passwords never reach this service;
the API verifies Supabase JWTs.

## Planned API surface

```text
GET    /health/live
GET    /health/ready

GET    /api/v1/courses
GET    /api/v1/courses/{slug}

GET    /api/v1/me
PATCH  /api/v1/me

GET    /api/v1/me/enrollments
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

Endpoints are indicative until the scaffold lands.

## Planned data model

`profiles`, `courses`, `modules`, `enrollments`, `module_progress`, `orders`,
`payments`, `payment_events`, `refunds`, `contact_submissions`, `audit_logs`.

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

## Planned environment variables

```dotenv
APP_ENV=development
DATABASE_URL=postgresql+asyncpg://...
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...
RAZORPAY_KEY_ID=...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...
CORS_ORIGINS=http://localhost:5173
```

Secrets belong in `.env` locally and in the deployment platform's secret store.
Never commit them.

## Local setup

Setup instructions will be added with the FastAPI scaffold. Planned flow:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Start the local Supabase stack (Auth, Storage, Postgres)
supabase start

# Apply the application schema
alembic upgrade head

# Run the API
uvicorn app.main:app --reload --port 8000
```

## Next step

1. Scaffold FastAPI, settings, database, Alembic, health checks, and Docker.
2. Add the schema and seed the existing six-course catalog with
   `price_paise = null`.
3. Add Supabase JWT verification and student profile/enrollment endpoints.
4. Add Razorpay orders, signature verification, webhooks, and tests in test
   mode.
5. Add production hardening: rate limits, structured logs, Sentry, CI,
   backups, and deployment.

## Repositories

- Frontend: https://github.com/YUVEXA7/website
- Backend: https://github.com/YUVEXA7/webbackend
