# Implementation checklist and acceptance gates

Checked boxes represent completed verified work through Phase 8. Research training is explicitly separated from operational eligibility. Unchecked items include live station access, full official AQI validation and later phases. Phase 7 application verification is complete; Phase 8 native preparation/testing is verified; container execution remains blocked by the absent Docker engine. See [actual results and release gates](testing.md).

## Phase 1 — architecture and planning

- [x] Inspect the complete existing repository, hidden files and Git state.
- [x] Read the attached master requirements and apply the explicit Phase 1-only scope.
- [x] Inventory existing technologies (none) and inspect prerequisite command availability.
- [x] Define modular monorepo architecture, worker boundaries and deployment direction.
- [x] Plan Next.js/React/TypeScript/Tailwind navigation, visual system and honest UI states.
- [x] Plan Python/FastAPI persistence, security, reliability and operational controls.
- [x] Define PostgreSQL entities, relationships, time semantics, uniqueness and query indexes.
- [x] Define REST requests/responses, authorization, errors, pagination and source semantics.
- [x] Plan provider integration, licensing gates and India-specific coverage validation.
- [x] Plan leakage-safe ML, baselines, evaluation, AQI and model artifact lineage.
- [x] Create initial directories, README, status, environment template and ignore rules.
- [x] Verify required files, local links, scaffold markers and Git whitespace checks.
- [x] User review/acceptance of Phase 1 and explicit Phase 2 authorization.

## Phase 2 — backend foundation

- [x] Verify Python 3.12 compatibility, select and lock dependencies; document environment setup.
- [x] Set up FastAPI app factory, versioned routers, Pydantic settings and structured logs.
- [x] Validate environment secrets; introduce CORS and common error/request-ID envelopes.
- [x] Configure PostgreSQL and SQLAlchemy sessions with transaction rollback behavior.
- [x] Implement reviewed schema and Alembic baseline migration; no fake seed observations.
- [x] Apply schema to a disposable real PostgreSQL database and test constraints/revision keys.
- [x] Add liveness/readiness endpoints; test database-down readiness behavior.
- [x] Add initial location/station/current/history contracts returning valid empty/unavailable states.
- [x] Implement core registration/login/refresh/logout, ownership and admin authorization foundation.
- [x] Verify migration upgrade, clean startup, OpenAPI, auth and endpoint behavior with pytest.
- [x] Record exact commands, tested versions and results before Phase 2 acceptance.

## Phase 3 — real-world data integration

- [x] Verify real Open-Meteo India requests, units, timestamps and attribution.
- [ ] Configure and verify OpenAQ credentials and permitted CPCB concentration dataset metadata.
- [x] Build provider registry plus separate AQ, weather, OpenAQ, CPCB and geolocation adapters.
- [x] Keep CPCB disabled until permitted official data/units/rights are verified.
- [x] Implement durable jobs, opt-in scheduler, leases/heartbeats, retry/backoff, shared spacing/cooldowns and bounded resumable backfill chunks.
- [x] Capture raw payload lineage; support verified station metadata; normalize/query transactionally.
- [x] Implement revision deduplication, quarantine, freshness and explicit unavailable states without semantic substitution.
- [ ] Build and test versioned CPCB AQI rules against official examples and edge cases.
- [x] Verify real payload retrieval and persisted records; record evidence without secrets.
- [x] Test provider-down/429/malformed/partial/unknown-unit cases; no synthetic live fallback.
- [x] Verify OSM map configuration, attribution and genuine-station-only GeoJSON contract.

## Phase 4 — machine learning

- [x] Collect and snapshot real 92-day modelled history, with explicit research provenance/availability limits.
- [x] Version cleaning rules, training-only EDA and feature schema; preserve real spikes.
- [x] Implement causal lags/rolling features and lagged weather; strict retrieval-availability masks.
- [x] Freeze chronological splits, purge gaps, rolling evaluation and naive benchmarks.
- [x] Actually train/evaluate Linear Regression, Random Forest and XGBoost for PM2.5/PM10/NO₂.
- [x] Serve six evaluated lead hours; never interpolate untrained hourly points.
- [x] Report actual MAE/RMSE/R² and valid MAPE subsets with counts, units and null reasons.
- [x] Register HMAC/SHA-verified artifacts, manifests, fitted preprocessing and model cards.
- [x] Implement prediction APIs, actual SHAP, conservative AQI gates and artifact/input failure states.
- [x] Implement delayed immutable error scoring and minimum-sample input drift monitoring; no invented intervals.
- [x] Verify strict operational training returns insufficient data and research promotion is rejected.
- [ ] Acquire sufficient station history and validate operational models against measured ground truth.
- [ ] Verify complete current CPCB gas/severe/rounding profiles before serving those AQI cases.
- [ ] Add calibrated prediction intervals only after separate calibration/coverage evidence.

## Phase 5 — frontend foundation

- [x] Lock and verify Next.js, React, TypeScript, Tailwind, Recharts, Leaflet and Lucide dependencies.
- [x] Build responsive shell, dark/light themes, shared states/source/timestamp components and typed API services.
- [x] Build all eleven requested pages with real read services and explicit unsupported states.
- [x] Build Indian location search, OSM attribution and verified station metadata/popups; withhold unsupported AQI markers.
- [x] Separate external hourly/daily forecast samples and opt-in research lead predictions/backtests.
- [x] Build source/spatial-series history, calendar aggregation and provenance-preserving CSV.
- [x] Build same-cohort model metrics, held-out charts and actual SHAP explanations.
- [x] Build real session/account reads and browser-local preferences; enforce role-gated admin reads.
- [x] Explain unavailable AQI/advisory/alert-write/delivery/consent workflows without nonfunctional buttons.
- [x] Verify typecheck, lint, unit/API tests, production build, nine browser journeys and real-data screenshots.
- [ ] Complete distributions/correlations, nested admin editors, server preference writes and consent/delivery after backend support.
- [x] Perform Phase 7 automated accessibility/query/client performance checks; manual assistive-device and production-load release gates remain documented.

## Phase 6 — application integration

- [x] Configure the trusted server-only API origin and regenerate exact OpenAPI TypeScript contracts.
- [x] Connect air quality/weather, locations, external/research forecasts, models, history/CSV and actual SHAP.
- [x] Connect real authentication, profile writes and persisted theme/timezone/default-location preferences.
- [x] Implement owned in-app alert CRUD, retained history, evidence-only evaluation, cooldown and deduplication.
- [x] Queue bounded real provider refreshes and expose truthful worker/provider failures.
- [x] Connect protected admin readiness/queue/audit/log reads, job submission and status.
- [x] Validate forms, safe retries, timeout/error/loading/empty states and timezone semantics.
- [x] Verify all six requested workflows against the real backend and real-data clone; verify new-city ingestion, account and admin paths.
- [x] Pass 128 backend tests, 24 frontend unit/API tests, nine real workflows, nine UI regressions and production build.
- [x] Verify migration 0006 reversibility on a disposable database; no test identities or fake environmental values in development.
- [ ] Enable email/push only after implementing verified-address/consent/provider delivery; currently explicitly unavailable.
- [ ] Obtain eligible official AQI and station validation before category-based advisories or operational model promotion.

## Phase 7 — testing and optimization

- [x] Test AQI boundaries/completeness and provider malformed/missing/unavailable cases.
- [x] Test leakage guards, artifact failure, horizon rejection and insufficient training data.
- [x] Test PostgreSQL migrations, foreign keys, job recovery and alert idempotency.
- [x] Test expired tokens, rotation/reuse, CSRF, ownership and admin role enforcement.
- [x] Run frontend component/form tests and critical E2E paths including empty/stale states.
- [x] Measure query/API performance; optimize indexes/caching based on evidence.
- [x] Check accessibility, mobile behavior, secret exposure and safe CSV export.

## Phase 8 — local deployment and completion documentation

- [x] Create frontend/backend Dockerfiles, separate Docker environment template, safe secret generator, private build exclusions and seven-service Compose configuration.
- [x] Validate Compose schema/interpolation, migration dependency and loopback/private-database exposure using official checksum-verified Compose 5.8.1.
- [x] Verify native standalone frontend, backend, PostgreSQL initialization/start, full fresh migrations, genuine provider ingestion and existing trained-model inference.
- [x] Provide foreground native commands and an audited local operator admin command; test configuration preservation and role safety.
- [x] Rerun 153 backend tests, 28 frontend unit tests, 15 standalone browser checks and nine real-data workflows; record actual evidence.
- [x] Prepare README, architecture/data-source/ML/AQI/API/testing/deployment/demo documentation and the final completion report with honest limits.
- [ ] Build/run Docker images and verify full Compose workflows on a machine with a Docker engine; currently blocked/unverified.
- [ ] Verify container artifact portability, volume permissions, backups/restores, restart/rollback and image audits.
- [ ] Configure/verify HTTPS, private TLS database, least-privilege roles, distributed ingress limits and production load targets before public release.
- [ ] Complete official AQI/station validation, external delivery/consent/recovery and remaining product scope before claiming those features.

See [completion report](project_completion_report.md) for delivered features, actual results, setup/demo instructions and future enhancements. No public deployment or unverified feature completion is claimed.
