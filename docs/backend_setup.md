# Backend foundation setup and operation

Phase 6 uses API v0.6.0 and migration `0006`. Run the environmental worker for queued frontend refreshes and the optional in-app evaluator for ongoing alert checks. See [integration startup and real workflow verification](integration.md).

Phase 4 extends this foundation with [ML training, predictions and monitoring](ml_pipeline.md). Phase 3 remains the environmental foundation. See [environment integration](environment_integration.md) for providers, ingestion, scheduling, geography and the actual live verification report.

Python 3.12 and PostgreSQL 16+ are supported by this implementation. The verified environment uses Python 3.12.6 and PostgreSQL 16.16 on Windows. `backend/requirements.lock.txt` pins the complete tested environment; `pyproject.toml` declares direct dependencies and test configuration. No Docker installation is needed for this phase.

## Install

Run from the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

An existing project-local virtual environment has already been installed for this workspace. Activation is optional; using the explicit Python path avoids PowerShell activation restrictions.

## Database and environment

Use an empty development database owned by a dedicated development role. With a normal PostgreSQL installation:

```powershell
createuser -U postgres --pwprompt aerosense
createdb -U postgres --owner=aerosense aerosense
createdb -U postgres --owner=aerosense aerosense_test
```

These commands require PostgreSQL command-line tools on PATH and a configured administrator account. They create databases, not tables. Application tables are created only by Alembic, never automatically at app startup.

If `.env` does not already exist, copy `.env.example` to `.env`; preserve an existing configured file. Set:

- `DATABASE_URL`: `postgresql+psycopg://<user>:<url-encoded-password>@127.0.0.1:5432/aerosense`.
- `JWT_SIGNING_SECRET`: independently generated random secret of at least 32 characters. Generate locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and store privately.
- `CORS_ORIGINS`: comma-separated trusted frontend origins, initially `http://localhost:3000`.
- Optional pool size, connection timeout, token lifetimes and log level as shown in `.env.example`.

The root `.env` is loaded consistently regardless of command working directory; process environment overrides it. Missing/invalid required configuration stops app creation. Production requires HTTPS CORS origins and database `sslmode=verify-full` or `verify-ca` with appropriate CA configuration. Use separate production migration and least-privilege application roles; never use the local development superuser in production.

All PostgreSQL sessions set UTC and a 10-second statement timeout. The engine uses bounded pooling, pre-ping, connection timeout and hidden SQL parameter logging. Request sessions roll back on errors and close reliably; write services commit explicitly. Datetimes are stored with timezone support; local display remains a frontend responsibility.

### This workspace's isolated database

For verification, official EDB PostgreSQL binaries were SHA-256 checked and extracted into ignored `.local/pgsql`. A development cluster lives in `.local/pgdata-verified`, listens only on `127.0.0.1:55433`, and uses SCRAM password authentication. Random credentials and a JWT secret were stored only in ignored local files. This is development tooling, not deployed infrastructure. The initial restricted-sandbox attempt in `.local/pgdata` is unused.

If the local cluster is stopped, run this in a separate PowerShell terminal and keep it open:

```powershell
.\.local\pgsql\bin\postgres.exe -D .local/pgdata-verified -h 127.0.0.1 -p 55433
```

The existing root `.env` points to that cluster. Stop it cleanly from another terminal:

```powershell
.\.local\pgsql\bin\pg_ctl.exe -D .local/pgdata-verified -m fast -w stop
```

The `.local` folder is not committed; other machines should install PostgreSQL normally. The local role owns the development/test databases and is intentionally for development only. The `aerosense` database now contains real Phase 3 provider data and a verified New Delhi location. It contains no synthetic production seeds or station readings. Phase 4 adds actual trained research models, clearly separate from operational eligibility.

## Migrations and server

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini current
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini check
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Swagger: <http://127.0.0.1:8000/docs>. OpenAPI: <http://127.0.0.1:8000/openapi.json>. Migration `0001` creates the foundation; migrations through `0004` extend it to 33 domain tables, correct humidity percent escaping and explicitly enforce observation coordinate constraints, without data seeds. Migration downgrade removes tables and is destructive; use it only on a disposable test database when verifying migration reversibility.

## Implemented endpoints

| Method | Path | Behavior |
|---|---|---|
| GET | `/api/v1/health` | Process liveness, independent of database |
| GET | `/api/v1/health/ready` | Database reachability, 503 on failure |
| GET | `/api/v1/air-quality/locations` | Persisted locations; India default, name search and cursor pagination |
| GET | `/api/v1/air-quality/stations` | Persisted stations for required location; optional source filter |
| GET | `/api/v1/air-quality/current` | Latest revision/latest period per series, explicit provenance and freshness |
| GET | `/api/v1/air-quality/history` | Period-end `[start,end)` history, latest revisions, source/station filters and pagination |
| GET | `/api/v1/models` | Stored model metadata and training lineage, never fabricated metrics |
| GET | `/api/v1/alerts` | Only authenticated user's stored rules |
| POST | `/api/v1/auth/register` | Argon2id password hashing, preferences and audit record |
| POST | `/api/v1/auth/login` | Short-lived signed JWT plus HttpOnly refresh cookie |
| POST | `/api/v1/auth/refresh` | Rotating refresh session; reuse revokes the family |
| POST | `/api/v1/auth/logout` | Family revocation and cookie clearing |
| GET | `/api/v1/users/me` | Authenticated public profile fields |

Lists return an empty array when no stored resources exist. Unknown locations/stations return 404; valid locations without observations return unavailable current data and empty history. There are no fictional seeded locations; Phase 3 resolves real upstream location IDs and ingests real data. AQI is explicitly null with `AQI_ENGINE_NOT_IMPLEMENTED` until the official-rule engine is verified. These stored-data read endpoints do not invoke providers or train models; ingestion runs through operator CLI or queued jobs.

History currently accepts `interval=hour` only and preserves stored measurement periods. Daily aggregation, bbox station search, additional standards and CSV exports remain later contracts; unsupported query fields/values return 422. Model queries accept evaluated lead hours 1..72 as metadata filters. Current reads cap each domain at 200 series and warn if truncated; selecting a station narrows scope. No values from different sources are averaged together.

The success/error envelopes and typed schemas appear in OpenAPI. Time-range validation requires offset-aware datetimes and at most 366 days. Cursors are HMAC-signed, stable by time/UUID, and bound to the original filters and user scope. They are not snapshot isolation across concurrent ingestion. Error bodies never echo credentials, raw SQL, validation inputs or stack traces.

## Authentication and reliability

Use `Authorization: Bearer <access_token>` for alerts/profile. Access tokens validate issuer, audience, expiry and active session/user state. Refresh tokens are random, only SHA-256 hashes are stored in PostgreSQL, and rotation is locked transactionally. `X-CSRF-Protection: 1` is required for refresh/logout; supplied Origin must be trusted. Cookies are HttpOnly/SameSite Strict and Secure in production; development loopback HTTP is supported. Roles are stored server-side; Phase 3 adds admin ingestion endpoints; no role-grant API is exposed.

Per-process bounded rate limiting allows 120 read requests/minute and 20 auth requests/minute per direct client IP; liveness/readiness are exempt. Configure trusted ingress/distributed limits before scaling. Forwarded headers are not used as client identity by the limiter. Email verification, password recovery, notification consent UI are not implemented. Owned in-app alert writes/history/evaluation are implemented; external delivery is unavailable. No email is sent.

Application logs use JSON with generated request IDs, route templates, status and duration. Passwords, bearer/refresh tokens, request bodies, raw query strings and exception messages are excluded. Uvicorn access logging is disabled in the documented command to avoid a separate unfiltered query log. Keep library debug logs disabled in deployment.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend/pyproject.toml backend/tests/unit -q
.\.venv\Scripts\python.exe -m ruff check backend
.\.venv\Scripts\python.exe -m ruff format --check backend
.\.venv\Scripts\python.exe -m pip check
```

For all tests, set `TEST_DATABASE_URL` privately to a separate PostgreSQL database whose name ends in `_test`, then run:

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend/pyproject.toml backend/tests -q
```

Without `TEST_DATABASE_URL`, PostgreSQL tests explicitly skip; this is not full integration verification. Tests apply migrations and compare metadata; synthetic records live only in test transactions and roll back. Never point tests at a development/production database. Migration round-trip verification used a separate `aerosense_migrations_test` database; it never downgraded development data.

Phase 3 provider adapters, ingestion jobs, opt-in scheduling and real Open-Meteo retrieval are now implemented. Actual research ML training, inference and monitoring are implemented in Phase 4; see [ML pipeline](ml_pipeline.md). Configured station access, operational validation and full official AQI rules remain pending.

## Phase 7 hardening

Migration 0007 adds current-air/weather seek indexes without modifying observation values. `MAX_REQUEST_BYTES=65536` bounds unsafe bodies before JSON parsing; `AUTH_CONCURRENCY=4` bounds concurrent auth work per process. Keep distributed ingress limits as a pre-release gate. Current/history reads withhold future retrievals and rejected quality values. ML cleaning shares quality rejection and unknown averaging remains unknown. Actual complete tests, migration verification and performance evidence are in the [Phase 7 report](testing.md).
