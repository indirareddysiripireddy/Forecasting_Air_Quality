# Phase 6 application integration

Phase 6 is implemented and verified. Phase 7 testing and hardening are complete; see [actual results and release gates](testing.md). Phase 8 local deployment preparation and native checks are documented in the [deployment guide](deployment.md); container execution remains blocked by the absent engine. The existing eleven-page frontend now connects to FastAPI for environmental data, weather, geography, external/research forecasts, model metrics/backtests/SHAP, history/CSV, authentication, account preferences, owned alerts and admin operations. No runtime demo data hides failures.

## Configuration and startup

The frontend calls same-origin `/api/v1`. Next.js rewrites requests to the trusted server-only `BACKEND_API_URL`, defaulting to `http://127.0.0.1:8000`. Configure it in `frontend/.env.local` if needed; restart Next.js after changing it. It is not a browser-exposed variable. The backend uses the root private `.env`; credentials and signing keys stay server-side. Use `http://localhost:3000` consistently with `CORS_ORIGINS` and refresh-cookie origin checks.

Start PostgreSQL first. From the repository root:

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

In a third terminal, from the repository root:

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.workers.ingestion
```

This worker processes durable city refresh and administrator ingestion jobs. A queued job is not a completed retrieval. Provider failures remain visible. For ongoing local **in-app** alert checks, use another terminal:

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.workers.alerts
# Or evaluate existing rules once:
.\.venv\Scripts\python.exe -m app.workers.alerts --once
```

The alerts page also has a working Evaluate now action. No email, browser push or external messaging service is enabled. Administrator training jobs require the separate existing `python -m app.ml.worker` process. Research models are never automatically promoted.

## Generated contracts and client behavior

```powershell
cd frontend
npm run generate:api
npm run typecheck
npm run lint
npm run format:check
npm test
npm run build
```

`backend/scripts/export_openapi.py` exports the public schema without querying or seeding data. `frontend/scripts/generate-api.mjs` generates and formats `src/lib/generated/openapi.json` and `schema.d.ts`; `src/lib/types.ts` derives consumed contracts from those definitions. Backend output is validated through Pydantic response models. TypeScript 5.9.3 is pinned because the OpenAPI generator declares a TypeScript 5 peer requirement; incompatible peers were not forced.

The API service handles structured failures, request identifiers, validation details, timeout/cancellation, bounded pagination and safe-read retries. GETs can retry transient failures with bounded backoff. A long Retry-After is surfaced instead of repeatedly hitting the API. Mutations are not automatically retried after network/provider failures. An authenticated 401 can refresh once and replay once; concurrent refresh rotation is deduplicated. Failed refresh clears the authenticated UI. Tokens remain in memory; refresh cookies are HttpOnly. Late protected responses are discarded after account changes, and a failed retried resource does not invalidate a successfully refreshed session. Login/logout wait for pending refresh rotation. Server authorization and ownership apply independently of UI gating.

Current/history resource keys include location/source/filter scope, so a late response never appears under a new city or pollutant. Missing data remains null. Old valid values may remain visible with their actual timestamps and a failed-refresh notice; failures never imply successful fresh retrieval.

## Real environmental refresh

| API | Behavior |
|---|---|
| POST `/locations/{id}/refresh` | Queues only Open-Meteo air-quality/weather jobs for an existing real location; 1 recent day, up to 72 forecast hours |
| GET `/locations/{id}/refresh-status?ids=...` | Reads at most two matching environmental jobs; never exposes arbitrary/private job payloads |
| GET `/air-quality/current` | Retained readings with original source, quality, sample and retrieval times |
| GET `/forecast/hourly` | Explicit third-party atmospheric forecast |
| GET `/forecast/model` | Exact research/operational model scope, with experimental opt-in |

The dashboard requests a bounded refresh once when selected modelled data is unavailable/stale; its refresh action also works manually. Forecasting has a provider-refresh action. A recent successful/partial retrieval may be reused for ten minutes. Per-location/provider time-slot keys prevent duplicate jobs; provider caches, rate handling and immutable observation revisions remain active. The public refresh route is limited to five requests per minute per server-observed peer and supports no arbitrary provider URL or bulk-history request. Ingress/distributed throttling remains deployment work.

Station observations are never replaced with grid estimates. AQI remains unavailable because current data does not satisfy the verified averaging/methodology requirements. No AQI marker, category or health recommendation is invented. Sparse research leads are point predictions; held-out charts remain historical modelled-target evaluation, not live station validation.

## Authentication and preferences

- Existing registration/login/refresh/logout and `/users/me` are connected and verified through the proxy and real cookies.
- GET/PATCH `/users/me/preferences` persists theme, validated IANA timezone and an existing default location for the authenticated owner.
- PATCH `/users/me` changes the owner's display name only; role/email/password fields are rejected.
- Saved preferences restore after authentication/reload. Environmental charts/daily grouping use the location timezone; alert/admin event display uses the saved preference timezone. Historical date filters explicitly use UTC start/exclusive-end boundaries.
- Browser theme/source/location overrides are labelled separately. Source selection remains browser-local; saving account defaults requires the explicit save action.

## Alert management and evidence

| API | Behavior |
|---|---|
| GET/POST `/alerts` | Owned rule list and validated creation; up to 100 nondeleted rules per account |
| PATCH/DELETE `/alerts/{id}` | Owned update or soft deletion; genuine history is retained |
| POST `/alerts/evaluate` | Evaluates only the authenticated owner's rules; rate-limited |
| GET `/alerts/history` | Cursor-paginated owned events, including retained events of deleted rules |

The implemented write contract accepts location, metric (`aqi`, PM2.5, PM10, NO₂, SO₂, CO, O₃), finite nonnegative threshold, station/modelled kind, in-app channel, enabled flag and cooldown 15–10080 minutes. AQI thresholds are limited to 500. Units are derived server-side, preventing ambiguous client units. Forecast alerts and email channels are rejected rather than pretending delivery is implemented.

AQI rules reference the explicit conservative CPCB profile already defined in Phase 4. Saving a rule creates only standard metadata and the rule, never an AQI result. Evaluation requires two compatible fresh persisted eligible AQI results; today's instantaneous modelled samples cannot generate an AQI event. The complete tested AQI workflow therefore correctly ends with **waiting** and **empty history**.

Concentration rules compare consecutive available samples within the same source/spatial series. Freshness, immutable revision, coordinate, timestamp semantics, provider quality, threshold crossing and cooldown checks apply. Informational modelled/unit-conversion flags are retained, not mistaken for invalid readings; actual provider flags, missing/unknown quality and stale evidence prevent triggering. Evidence retains source/station/series kind, sample time, threshold, units and quality flags. Rule locking and unique evidence keys deduplicate repeated evaluation. A delivery marked sent for `in_app` means the event was persisted for authenticated in-app history, not that an email/push was sent.

Migration `0006` adds soft deletion and a rule/time event index; the existing 35 domain tables are preserved. No scientific data or model scores are seeded.

## Administrator integration

Role-protected system status returns actual queue counts; ingestion/training logs and redacted audit history are connected. Forms enqueue real ingestion or existing-dataset PM2.5 +24h research training and expose actual job status/error codes. Idempotency keys are retained per submitted payload for safe manual retry. No user role grants or automatic model promotion are exposed. Other training scopes remain available through the existing authenticated API.

## Verification and repeatability

Actual results: **128 backend tests**, **24 frontend unit/API tests**, **nine real-backend browser workflows**, and **nine isolated UI regression journeys** passed. Strict typing, lint, formatting, dependency and production-build checks passed. Migration 0006 upgrade/downgrade/re-upgrade was checked only on a disposable database. See [Phase 6 evidence](verification/phase6_integration.json).

Real browser verification used an isolated clone of genuine local development data, not mocked API responses or invented environmental values. It covered all six requested workflows, persistent account/auth settings, protected admin reads/job submissions and a newly resolved Bengaluru location with real provider ingestion. Synthetic identities and test-created alert rules stayed in the isolated database; no test account or fake reading was added to the development database. Automated tests blocked basemap tile traffic while keeping actual geographical/provider APIs active.

To reproduce with local development PostgreSQL, real ingested data/model artifacts and Microsoft Edge installed:

```powershell
# Root. Fixed isolated database: aerosense_workflows_test. Existing data is reused, not deleted.
.\.venv\Scripts\python.exe -X utf8 backend/scripts/prepare_workflows.py
.\.venv\Scripts\python.exe -X utf8 backend/scripts/run_workflow_api.py
# Another root terminal:
.\.venv\Scripts\python.exe -X utf8 backend/scripts/run_workflow_worker.py
# Another terminal, frontend directory. Stop another Next dev process in the same directory first.
$env:BACKEND_API_URL = 'http://127.0.0.1:8001'
$env:PORT = '3001'
npm run dev
# Another root terminal:
.\.venv\Scripts\python.exe -X utf8 backend/scripts/run_workflows.py
```

PostgreSQL tools are discovered under `.local/pgsql/bin`, `AEROSENSE_PG_BIN`, or PATH. Preparation refuses production/remote sources; it never drops or overwrites an existing workflow database. The ignored archive is private local development data. Real workflow tests are gated off in ordinary Playwright runs; the guarded runner explicitly selects the isolated stack. The role helper refuses every database except `aerosense_workflows_test` and only accepts workflow identities. Stop temporary servers afterward and restore the normal 3000/8000 preview.

## Remaining boundaries

No email/push delivery, complete official CPCB engine, personalised health advisory, operational station-ground-truth model promotion, broad user/role administration, production deployment or distributed limiter was added. Those unavailable capabilities are visible and honest. The checks above preserve Phase 6 integration verification. Phase 7 expanded accessibility/security/performance and application checks are recorded in the [Phase 7 report](testing.md).
