# Application testing and release boundaries

Verified on 2026-12-10, Asia/Kolkata, on this Windows workspace. Phase 7 evidence is preserved below; the Phase 8 deployment verification section records the current expanded results. This is application verification with actual results, not certification or an independent penetration test. The [machine-readable summary](verification/phase7_summary.json) cross-checks the retained test/audit evidence.

## Test scope and evidence

| Check | Result | Evidence |
|---|---|---|
| Full backend suite with PostgreSQL and deprecations as errors | 147 passed, no skips, 116.56 seconds | [JUnit](verification/phase7_backend_tests.xml) |
| API operation coverage | All 45 method/path operations requested, all 45 exercised with a 2xx response | [Per-operation statuses](verification/phase7_endpoint_coverage.json) |
| Frontend unit/API client tests | 28 passed, two files | [Unit results](verification/phase7_frontend_tests.json) |
| Isolated browser regressions | 15 passed on the optimized production build, 1.8 minutes | [Browser results](verification/phase7_browser_tests.json) |
| Real-data user workflows | Nine passed, 48.8 seconds, no mocked environmental payloads | `frontend/tests/e2e/integration.spec.ts` |
| Populated-chart accessibility | No violations on real forecast, model comparison and history pages | [Forecast](verification/phase7_real_forecast_accessibility.json), [models](verification/phase7_real_models_accessibility.json), [history](verification/phase7_real_history_accessibility.json) |
| Production build | Compiled, typechecked and prerendered successfully | All 11 application routes |
| Automated accessibility | No violations across all 11 pages in dark and light themes | [Dark](verification/phase7_accessibility_dark.json), [light](verification/phase7_accessibility_light.json) |
| Responsive overflow | All 11 pages at 360, 768 and 1440 pixels passed | `accessibility.spec.ts` |
| PostgreSQL migration | Upgrade to 0007, downgrade to 0006, re-upgrade and metadata check passed | [Round trip](verification/phase7_migrations.json) |
| Real external requests | Open-Meteo air quality and weather both HTTP 200 | [Timestamped responses](verification/phase7_external_requests.json) |
| Dependency advisories | npm audit and pip-audit reported zero known vulnerabilities | [npm](verification/phase7_npm_audit.json), [Python](verification/phase7_python_audit.json) |

The operation matrix measures endpoint execution and response status, not branch coverage. Assertions in the tests verify response contents, ownership, persistence and scientific behavior. PostgreSQL fixtures use a database ending in `_test` and rollback every synthetic record. Explicit browser fixtures exist only in tests; runtime application code does not import them. The real workflow database is a guarded clone of genuine local project data, with test accounts confined to that clone.

## Backend and scientific checks

Tests cover validation and sanitized errors; database outage readiness; foreign keys, coordinates, concentration constraints, duplicate revisions and provenance; latest correction and half-open history ranges; pagination signatures and scope; cache expiry, retrieval timestamps and provider cooldowns; job retries, exhausted leases and idempotency; malformed/missing/non-finite provider responses, 4xx/5xx errors, timeouts and Retry-After handling; unit normalization without unsupported conversions; station/grid/forecast identity; and geocoding validation.

ML tests actually fit Linear Regression, Random Forest and XGBoost on isolated test-only data. They verify chronological features, leakage guards, insufficient-data behavior, real metrics, SHAP additivity, artifact integrity, persisted inference reuse, unsupported horizons, delayed ground truth and monitoring idempotency. These test fits are not production training claims. Existing 57 research models and 684 actual evaluation metrics remain scientifically gated.

AQI tests verify published finite breakpoints and conservative completeness rules, withheld unsupported gas/severe/rounding cases, missing periods and pollutant requirements. Phase 7 adds rejection of every negative, non-finite or nonnumeric hourly input before aggregation; an invalid hour cannot disappear inside a valid-looking mean. Unknown averaging semantics remain unknown. Provider-rejected measurements are withheld from available values while their raw database evidence is retained. Future-retrieved corrections cannot appear before retrieval time. Dashboard, alerts, ML cleaning and predicted AQI share conservative quality rejection rules; unknown/failure flags cannot silently enter training or inference.

Available real samples still do not establish eligible official CPCB AQI windows. No invented live AQI, category, alert event or operational accuracy claim is introduced.

## Real workflow results

All six requested journeys passed: dashboard city selection with real pollutant/weather data; future external and opt-in research prediction; comparison of three actual trained algorithms; historical date filtering and provenance CSV export; owned AQI rule creation/edit/disable with honest waiting and empty history; and real location search/selection. Three additional journeys verified persistent account/auth settings, administrator role and queue/audit writes, and Bengaluru provider retrieval. A first forecast attempt correctly returned `STALE_OR_MISSING_INPUTS` from the aged clone. The test now requests genuine provider refresh before expecting a prediction; freshness and missing-input guards were preserved. The rerun passed all nine journeys.

The [real dashboard screenshot](verification/phase7_dashboard.png) was visually inspected. It shows explicit modelled provenance, retrieval/sample times, real concentrations/weather, retained history and unavailable AQI.

## Browser checks and fixes

Navigation, source/theme persistence, mobile drawer/Escape/focus, location selection, dashboard empty states, retry controls, research opt-in, historical aggregation and CSV, account/admin role views, invalid registration/password/timezone forms, unavailable tiles and blocked browser storage are tested. Invalid forms issue no write, and genuine API rejections have visible errors. Test fixture routes distinguish location refresh from auth refresh; production assertions use visible accessible headings so hidden prefetched route content is not mistaken for duplicate visible UI. Map station names are inserted as text: an explicit malicious test name remains inert. Verified station markers support keyboard activation and have accessible names. Geography markers are clearly labelled as selected geography, not verified monitoring stations.

The audit found and corrected accessible-name mismatches on the logo/account link, unnamed map buttons, and insufficient cyan/emerald contrast in light mode. Browser storage access now fails safely when privacy settings deny it; API/auth initialization continues. The responsive check detects document overflow at three widths. Automated checks do not replace manual screen-reader and assistive-device testing. Public OSM tiles are deliberately blocked in automated tests to avoid bulk tile traffic; the application retains attribution and reports offline tiles honestly.

## Security review and fixes

- Unsafe request bodies are bounded to 64 KiB before JSON parsing, including streamed bodies without Content-Length. Tests verify structured 413 responses without reflected payloads, including allowed-origin CORS behavior.
- Concurrent auth requests are bounded to four per process by default, protecting expensive password work. Capacity is released on errors. Settings expose `MAX_REQUEST_BYTES` and `AUTH_CONCURRENCY` with bounded validation.
- Passwords use Argon2id and are bounded by schema length. Login uses generic credential errors and a dummy hash for absent accounts. No plaintext password or refresh token is stored.
- JWT verification requires issuer, audience, expiry, subject and session claims. Tests cover invalid/expired tokens, disabled accounts, logout revocation, rotation/reuse family revocation, ownership and server-side administrator roles. Registration cannot grant a role.
- Access tokens remain in browser memory; refresh cookies are HttpOnly/SameSite Strict and Secure in production. Refresh/logout require a CSRF header and reject supplied hostile origins. CORS uses explicit validated origins, with no wildcard credential policy.
- Logs allowlist request metadata and omit payloads, credentials, query strings and raw exception messages. API errors are sanitized. Private responses use no-store. CSV tests cover formula injection handling.
- Existing bounded limits enforce 20 auth and 120 other requests per peer/minute per process; public location refresh has its own budget. Spoofed forwarded peer headers cannot evade them. Run Uvicorn with `--no-proxy-headers --no-access-log` as documented.

The exact configured-secret scan excludes private ignored configuration and includes source/docs and built public static assets. It prints only secret types and paths, never values; see the [scan result](verification/phase7_secret_scan.json). This complements ignore rules and server-only provider keys, not a guarantee that every possible credential pattern is detectable. pip-audit ran in `.local/audit-venv` so its dependencies do not contaminate the application lock. Audits report known advisories at the verification date; native libraries and unknown vulnerabilities are outside their scope.

## Measured optimization

Twelve warm read-only samples per query were collected against genuine local data before and after the changes. p95 uses nearest rank (the maximum of 12). These are local microbenchmarks, not concurrent-load SLOs.

| Query | Rows | Before median / p95 | After median / p95 |
|---|---:|---:|---:|
| Current air quality | 6 | 106.56 / 117.43 ms | 6.71 / 8.68 ms |
| Current weather | 6 | 57.81 / 66.00 ms | 7.02 / 9.67 ms |
| Seven-day PM2.5 history | 167 | 22.25 / 63.45 ms | 22.61 / 78.82 ms |

Current reads use a per-series indexed latest-row lookup rather than ranking the entire observation history twice. Migration 0007 adds matching air/weather indexes; eager source/series relationships avoid per-measurement queries. A 20-series regression asserts two SELECTs including relationship access and ensures missing corrections are not replaced with older values. History did not improve in this sample and is not claimed as improved. Full plans and timings: [baseline](verification/phase7_queries_baseline.json), [optimized](verification/phase7_queries_optimized.json).

The client coalesces simultaneous identical safe reads within the same authentication scope. Explicit cancellation lifetimes and writes remain independent; successful writes invalidate pending-read sharing. Live/history/forecast/private responses receive no new TTL cache. Only static map configuration is cached for one minute. Tests verify actual request counts, TTL expiry and mutation behavior. Historical filtering/aggregation is memoized and reuses one timezone formatter per aggregation. Existing provider response caching remains source-aware and preserves original retrieval time.

## Reproduce

Use the installed root `.venv`, private `.env` and local PostgreSQL. Configure `TEST_DATABASE_URL` privately to a disposable database ending in `_test`; never use development/production for test fixtures.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -p backend.tests.coverage_plugin -c backend/pyproject.toml backend/tests -q -W error::DeprecationWarning
.\.venv\Scripts\ruff.exe check backend
.\.venv\Scripts\ruff.exe format --check backend
.\.venv\Scripts\python.exe -m pip check
cd frontend
npm ci
npm run typecheck
npx eslint . --max-warnings 0
npm run format:check
npm test
npx playwright test tests/e2e/workspace.spec.ts tests/e2e/accessibility.spec.ts
npm run build
npm audit
```

Browser checks require a running frontend on localhost:3000 and installed Edge. See [integration setup](integration.md) for the isolated real-data workflow API/frontend/worker on ports 8001/3001 and `backend/scripts/run_workflows.py`. The full real workflow suite must be run explicitly; a default Playwright invocation skips it unless `AEROSENSE_REAL_E2E=1`. Record those skips honestly. Query benchmark scripts read genuine retained data and do not seed it. The `baseline` label is reserved for a pre-change checkout; rerunning it on current code does not recreate the historical baseline.

## Outstanding release gates

Phase 8 supplies local deployment assets and native verification; Docker execution remains unverified. Before public/multi-instance release, configure and verify HTTPS/private database/secrets, trusted ingress and distributed rate limits, backup/restore and worker restart/rollback operations. The current limiter and auth concurrency gate are process-local, not a distributed defense. Production throughput, resource saturation, cross-browser Safari/Firefox behavior and manual screen-reader coverage have not been established.

OpenAQ needs configured access, and CPCB ingestion needs an authorized dataset/interface with a verified manifest. Their absence remains explicit; Open-Meteo estimates cannot substitute for observed station truth. Full official AQI methodology, station-ground-truth/point-in-time validation and operational ML promotion remain blocked. AQI alert evaluation correctly waits without eligible evidence. Email/push delivery, verified-address/password-recovery flows and consent controls remain unavailable; existing alerts are authenticated in-app records. These are documented release/scientific boundaries, not hidden successful tests.

## Phase 8 deployment verification

Phase 8 reran the expanded suite: **153 backend tests passed** (0 skips, 103.37 s), **28 frontend unit/API tests passed**, **15 standalone production browser checks passed** (138.00 s), and **nine genuine-data workflows passed** (133.21 s). New tests verify random non-overwriting configuration and audited/idempotent local operator role grants, including production/inactive/missing-user rejection. The complete 45-operation API matrix still has successful responses for all operations.

A separate native PostgreSQL cluster was freshly initialized/started, migrated through 0007 and checked for metadata consistency (35 domain tables). Real geocoding and AQ/weather ingestion succeeded, current API reads returned genuine modelled measurements, and inference correctly reported no model in that new database. The preserved native database's existing signed research model then produced a real prediction after provider refresh. No new production training metrics or operational promotion are claimed.

The standalone frontend build/copy/start, native API/migration helpers, static checks and proxy contract comparison passed. Official Compose 5.8.1 configuration parsing, health/migration dependency and loopback exposure checks passed. **Docker image builds/container execution remain unverified: no engine is installed.** The native check does not establish Linux container compatibility, read-only container behavior or volume/backup restore.

Use [Phase 8 summary](verification/phase8_summary.json), [backend JUnit](verification/phase8_backend_tests.xml), [frontend unit results](verification/phase8_frontend_tests.json), [browser results](verification/phase8_browser_tests.json), [real workflow results](verification/phase8_real_workflows.json), [fresh install](verification/phase8_fresh_install.json), [inference](verification/phase8_native_inference.json) and [Compose validation](verification/phase8_compose_validation.json). Current known-advisory audits: [npm](verification/phase8_npm_audit.json), [Python](verification/phase8_python_audit.json); [configured-secret scan](verification/phase8_secret_scan.json) includes native/Docker values in source/docs/public assets. The same advisory/hash/native-library/penetration-test limitations explained above still apply.

For Phase 8 endpoint evidence set `ENDPOINT_COVERAGE_REPORT=phase8_endpoint_coverage.json` before pytest; the default preserves the Phase 7 path for older commands. Browser evidence uses `AEROSENSE_VERIFICATION_PHASE=phase8`. Keep isolated and real browser artifacts in separate output directories if running them concurrently; shared artifact directories can produce harness cleanup failures. See [deployment](deployment.md) and [demo](demo.md) for exact startup and workflow commands.
