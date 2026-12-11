# Final project completion report

**Project:** AeroSense AI — Real-Time Air Quality Intelligence & Prediction Platform. **Academic title:** Forecasting Air Quality: A Data Science Approach for Air Pollution Prediction. Verified 2026-12-10, Asia/Kolkata.

**Outcome:** local deployment assets and documentation are delivered; the native application/demo is verified. Docker Compose configuration is verified, but Docker image build/container startup is **blocked and unverified** because Docker Engine/Desktop is not installed. The project is not declared a complete official AQI service, operationally validated forecasting product or public production deployment.

## Completed and verified application features

- Eleven responsive Next.js/React/TypeScript/Tailwind pages with dark/light presentation, Recharts, Leaflet/OpenStreetMap attribution and reusable loading/empty/error/stale states.
- Environmental dashboard, real Indian location search/resolution, actual grid pollutant/weather readings, source/units/coordinates/time provenance, verified station metadata when present and honest unsupported AQI.
- Modular real Open-Meteo AQ/weather/history integration, optional authorized OpenAQ/CPCB adapters, validation, normalization, timeouts/backoff/rate handling, shared response cache, duplicate/revision handling and database ingestion/quarantine logs.
- FastAPI/Pydantic/SQLAlchemy/PostgreSQL, Alembic migrations through 0007 and 35 domain tables. Forty-five versioned API operations have successful-response tests alongside validation/security/error assertions.
- Authentication, session rotation/reuse revocation, owner-scoped reads/writes, persisted profile/preferences, server-side roles, audit logs and a tested local operator admin command that refuses production and inactive/missing users.
- Owned in-app alert CRUD/history/evaluation with real evidence, freshness, cooldown and deduplication. AQI rules correctly wait when no eligible index exists; empty history is retained honestly.
- Real historical dataset collection, cleaning/quality handling, immutable snapshots, causal lag/rolling/calendar/weather features, chronological purged splits, LR/RF/XGBoost training/comparison, actual MAE/RMSE/R²/valid MAPE, persisted signed pipelines, SHAP and monitoring.
- Existing 57 research models and 684 genuine evaluation metrics preserved. Real signed-model inference succeeded in Phase 8 after recent provider refresh. This is modelled-target research, not station-ground-truth operational accuracy. No new production training metrics or model promotion are claimed in Phase 8.
- External atmospheric forecast views and explicit opt-in ML predictions, actual held-out comparisons, historical grouping/filters and provenance-preserving CSV export. No synthetic live readings or interpolated fake ML horizons.
- Structured sanitized logging/errors, exact-origin CORS, password hashing, request/auth work bounds, query indexes, bounded eager reads, safe-read request coalescing and static map-config caching. Actual Phase 7 local query measurements remain documented without claiming a load SLO.

## Deployment preparation delivered

Created frontend/backend Dockerfiles, root Compose configuration/build exclusions, Docker environment template, non-overwriting secret generator, foreground native startup helpers and local administrator operator tooling. The service graph has PostgreSQL, one-shot migrations, API, frontend and environmental/ML/alert workers. Loopback host bindings, private database networking, named persistent volumes, non-root app users and migration readiness dependencies are configured.

The standalone frontend build/start and asset packaging were actually exercised natively. The same Docker image build was **not** executed; a successful Node standalone run does not prove Debian image builds, native ML wheel compatibility, container volume permissions or read-only container runtime behavior.

Fresh native verification initialized a separate PostgreSQL 16.16 cluster, started it on an isolated loopback port, created a new database, ran all migrations, checked schema consistency, resolved real New Delhi metadata, ingested real AQ/weather responses and read them through the API. Its no-model inference result was correctly unavailable. The temporary cluster was stopped afterward; native development data was not reinitialized or replaced.

## Actual Phase 8 verification results

| Check | Actual result and evidence |
|---|---|
| Full backend pytest | **153 passed**, 0 failed/skipped, 103.37 s — [JUnit](verification/phase8_backend_tests.xml) |
| Endpoint execution | **45/45** operations with 2xx responses — [matrix](verification/phase8_endpoint_coverage.json) |
| Frontend unit/API client | **28 passed**, 0 failed — [JSON](verification/phase8_frontend_tests.json) |
| Standalone browser regression | **15 passed**, 0 failed/skipped, 138.00 s — [JSON](verification/phase8_browser_tests.json) |
| Genuine-data user workflows | **9 passed**, 0 failed/skipped, 133.21 s — [JSON](verification/phase8_real_workflows.json) |
| Accessibility | No automated WCAG 2/2.1 A/AA violations on 11 pages in both themes or real populated forecast/model/history pages — Phase 8 accessibility evidence files |
| Responsive layouts | 11 pages at 360/768/1440 px, no horizontal document overflow |
| Fresh PostgreSQL/migrations/providers | Passed, revision 0007, 35 domain tables, genuine AQ/weather ingestion — [fresh install](verification/phase8_fresh_install.json) |
| Real native inference | Passed after successful AQ/weather refresh — [inference evidence](verification/phase8_native_inference.json) |
| Native preview/API communication | Standalone frontend and proxy readiness HTTP 200; served/generated OpenAPI match — [startup](verification/phase8_native_startup.json) |
| Compose parser/service checks | Passed using checksum-verified official Compose 5.8.1 — [validation](verification/phase8_compose_validation.json) |
| Docker build/start | **Not run: no Docker engine installed** |
| Static/dependency checks | Standalone production build, TypeScript, ESLint, Prettier, Ruff and pip consistency passed; dependency/secret checks recorded in Phase 8 evidence |

The [machine-readable summary](verification/phase8_summary.json) checks retained evidence. Endpoint success counts do not imply every branch is covered. Browser fixtures are explicitly test-only and isolated; the real workflow suite mocks no environmental API payloads. Workflow identities stayed in the guarded test database; existing real development accounts were preserved. No useful files/data were deleted, no cloud deployment or external notification was performed, and no Git commit is claimed.

Testing caught a missing request UUID in the new operator audit record; it was fixed before the successful 153-test final run. A Windows verification-process handle issue required starting the isolated PostgreSQL server in its own supervised process; the final migration/ingestion run passed and the temporary server was stopped. These checks establish native behavior, not container behavior.

## Setup commands

See [deployment](deployment.md) for full prerequisites, private PostgreSQL configuration and Windows/POSIX differences. New native configuration only:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
python infrastructure/scripts/configure.py native
# Privately set DATABASE_URL, start PostgreSQL, then:
python infrastructure/scripts/local.py migrate
python infrastructure/scripts/local.py api
```

Separate terminals run `local.py ingestion`, `local.py ml-worker` and `local.py alerts`. From `frontend/`, run `npm ci` and `npm run build`; then use root `python infrastructure/scripts/local.py frontend`. For the verified standalone build, set `NEXT_STANDALONE=1` before building and use `local.py standalone` instead. The workspace preview remains [localhost:3000](http://localhost:3000), API [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Docker, once an engine is installed/running:

```powershell
python infrastructure/scripts/configure.py docker
docker info
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up --build -d --wait --wait-timeout 180
```

Generators preserve existing files. Native/Docker credentials and databases are separate. Do not use a fresh Docker environment as an implicit restore of native absolute paths/signatures; collect/train there or implement a deliberate tested migration. Do not remove named volumes containing useful data.

## Demo instructions

Follow the [nine-part demo script](demo.md). Start with real city/source/sample timestamps, then compare external and explicit research forecasts, actual same-cohort model scores, history/CSV, source/SHAP insights, persisted account preferences, waiting AQI alerts and protected admin jobs. Refresh genuine inputs before inference. Show no-data/provider-error/AQI-unavailable states openly. No default/demo administrator password is supplied; trusted local promotion requires an existing registered account and creates an audit event.

## Pending features and known limitations

1. **Container verification blocker:** install/start a local Docker engine, build images, verify Linux dependencies and artifact signatures, run Compose health/migration/ingestion/inference/workflows, and rehearse container restart/backup/restore. Configuration validation alone is insufficient.
2. **Scientific validation:** complete official CPCB AQI methodology/eligible averaging windows, authorized station history, historical point-in-time availability and station-ground-truth operational forecasting remain unresolved. Unsupported AQI cases stay null; research models stay unpromoted. Some long-lead models underperform naive baselines and negative R² remains visible.
3. **Provider coverage:** OpenAQ credentials/quota and permitted CPCB dataset/interface/manifest are not bundled; observed station coverage may be empty. Public Open-Meteo limits/licenses apply. OSM tiles need network/policy compliance; no bulk/offline tile cache is supplied.
4. **Account/delivery scope:** alerts are in-app. Verified addresses, recovery/consent and email/browser push are not enabled. Broad role administration and owned saved-location collections are future work.
5. **Public operations/security:** HTTPS, verified database TLS, least-privilege runtime/migration roles, trusted ingress/distributed limits, secret rotation, backups/restores, worker interruption/recovery, image scanning and production-load SLOs must be established before public release. Current process-local limits and demo database ownership are not multi-instance production infrastructure.
6. **Verification scope:** automated Edge tests are not manual assistive-device certification or Safari/Firefox coverage. Native database/model portability is not an audited cross-platform deployment. The project is not a medical decision system.

## Future enhancements

Obtain authorized long-term station data and point-in-time revisions; verify the full AQI standard against authoritative worked examples; improve chronological station-calibrated baselines and monitoring; add calibrated uncertainty only with valid holdouts; evaluate LSTM only with enough sequence data/resources; add consent-based external delivery/recovery flows; implement observed-station maps and richer source-specific analytics; add tested portable backup/artifact migration and container CI; then harden and measure a public deployment. None of these enhancements is represented as completed work.
