# Development status

Updated: 2026-12-10 (Asia/Kolkata). **Phase 5 frontend foundation completed. Phase 6 has not started.** Phase 4 research models and all useful existing backend/data files are preserved.

## Phase 5 delivered

Eleven responsive routes now exist: landing, dashboard, location explorer, forecasts, model laboratory, historical analytics, health advisory, pollution insights, alerts, account/preferences and admin.

The frontend uses Next.js 16.5.1, React 19.3.1, strict TypeScript 6.0.3, Tailwind 4.3.5, Recharts 3.11.3, Leaflet 1.9.4 and Lucide. Exact versions and transitive dependencies are locked in frontend/package-lock.json. Shared design tokens support dark navy/emerald/cyan and light themes, professional cards/charts, responsive navigation, reduced motion, keyboard focus, skip links and an Escape-enabled mobile drawer.

Reusable code lives under frontend/src/components, frontend/src/features and frontend/src/lib. Typed API interfaces, structured errors, request timeout/cancellation, cursor pagination and resource-key isolation prevent accidental stale-scope presentation. A trusted same-origin Next.js proxy keeps upstream configuration server-side. Access tokens stay in memory; refresh cookies are HttpOnly and concurrent refresh rotation is deduplicated.

### Working data interactions

- Dashboard: six pollutant cards, temperature/humidity/wind, source kind, selected location, sample/retrieval timestamps and genuine historical trends. Missing/stale/partial states are explicit.
- Explorer: real India-first city search/resolution and Leaflet/OpenStreetMap geography with attribution. Station markers/popups require verified stored metadata. No invented AQI markers.
- Forecast: separate third-party hourly forecasts and daily available-sample means; explicit research ML opt-in and exact trained leads; no fabricated hourly ML curve or uncertainty.
- Models: Linear Regression/Random Forest/XGBoost actual MAE/RMSE/R², same-cohort comparison, validation selection, lineage and held-out actual-versus-predicted plots. Negative scores remain visible.
- History: pollutant/date/source/spatial-series filters, hourly/daily/weekly/monthly summaries and working CSV export with provenance, quality and formula escaping. Incomplete means are not called complete AQI windows.
- Insights: actual stored SHAP contributions and provider metadata, with causality/research limitations.
- Account: real registration/login/logout/profile reads and clearly browser-local theme/location/source preferences.
- Alerts: authenticated owned-rule reads; admin: role-gated actual readiness, ingestion and training records.

AQI/categories remain unavailable because the backend supplies no eligible AQI. The health screen explains this and links official guidance; it invents no personalised recommendation. Alert writes/delivery, profile editing, server preference writes, email consent/verification and broader administrator workflows lack implemented backend/UI support and have no deceptive buttons. No runtime demo fixtures or fake live values are included.

### Verification

- All eleven routes built successfully and rendered in desktop/mobile browser checks.
- Nine Playwright journeys passed: all pages, theme/source persistence, errors/retry, location search, research unavailable state, mobile layouts/navigation, history/CSV, authenticated account/admin and Escape/focus restoration.
- **17 unit/API tests passed** across two files. Strict TypeScript, ESLint (no warnings), Prettier and the production build passed. Exact evidence is recorded below.
- Real local API smoke verification displayed New Delhi: six pollutant measurements, six weather records, three PM2.5 +24h models and twelve actual test metrics. Browser application errors: zero. Real AQI remained null.
- Screenshots were visually inspected in dark/light and mobile layouts. A short-height desktop sidebar overflow found during testing was fixed.
- No backend source change or database migration was needed for Phase 5. Earlier Phase 4 backend test results below are historical, not claimed as rerun in this phase.

Evidence: [frontend checks](phase5_frontend.json), [real API verification](phase5_frontend_real.json), [dark dashboard](phase5_dashboard_dark.png), [light dashboard](phase5_dashboard_light.png), [landing](phase5_landing.png), [mobile](phase5_dashboard_mobile.png).

### Run and pending work

With PostgreSQL/FastAPI running, use another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>. See [frontend setup, routes, checks and limitations](../frontend.md). The default trusted upstream is http://127.0.0.1:8000. No deployment occurred.

Review Phase 5 before beginning Phase 6. Remaining work includes broader end-to-end product integration, generated OpenAPI types, supported alert/preference/consent writes and delivery, eligible AQI/advisory data, operational station validation, full accessibility/performance audits and production hosting. No cloud deployment, automatic notification delivery, model promotion or Git staging/commit occurred.

## Preserved Phase 4 verification record


## Actual data and training

Real Open-Meteo history was collected for New Delhi. Targets are **modelled estimates, not measured station observations**. Historical publication/revision availability is unverified; explicit retrospective research mode is required. Strict availability mode honestly reports insufficient usable history.

- Dataset: `d2f4a0a9-c36f-45a1-bf64-50585f536800`.
- SHA-256: `661542593eaeced2b615b2fb6f51f8badaaa76febb7b3727366ace63a498ccfc`.
- 19,972 raw rows and 2,219 hourly positions, from 2026-09-09 00:00 UTC to 2026-12-10 11:00 UTC exclusive.
- Pollutant coverage 100%; weather coverage 80.44%. Missing/invalid values remain missing; one duplicate revision was removed.
- Actually trained **54 models**: Linear Regression, Random Forest and XGBoost for PM2.5, PM10 and NO₂ at 1/6/12/24/48/72 hours. Three earlier verification models remain: **57 successful research models**, **684 recorded split metrics**, **57 actual SHAP reports**.
- **Zero active operational models.** Research models cannot pass the operational promotion gate.

Several longer-lead models underperform naive benchmarks and have negative test R². These real results are preserved; they do not establish production accuracy. See [actual reports, metrics and plots](../reports/phase4/README.md).

## Implemented foundation

Canonical source: `backend/app/ml/`. Modules implement historical collection, immutable provenance-checked snapshots, cleaning, missing-value handling, outlier analysis, EDA, causal lag/rolling/calendar/weather features, chronological training, comparison, persistence, inference, SHAP, monitoring and queued training jobs.

Chronological partitions use a 72-hour purge and prevent horizon overlap. Imputation/scaling, outlier references and SHAP backgrounds use training data only. Rolling cross-validation stays inside training. Validation MAE selects algorithms; held-out test results do not affect selection. MAE, RMSE, R² and eligible MAPE accompany persistence/seasonal benchmarks. Features never use future realized weather, backward filling or fabricated targets.

Saved artifacts include fitted preprocessing pipelines, native XGBoost models, model cards, evaluations, held-out pairs and SHAP. Signatures/hashes, paths and library versions are verified before deserialization. Identical verified experiments are reused. Predictions store source kind, model, feature cutoff, actual issuance, hourly grid origin and exact lead; repeats do not duplicate records.

Monitoring scores only after later matching truth exists. Drift needs at least 30 distinct hourly origins. Actual monitoring is waiting with null performance/drift values. No future scores, confidence bands or automatic improvements are invented.

## APIs

All routes use `/api/v1`. See [API contracts and commands](../ml_pipeline.md).

| Method | Route | Purpose |
|---|---|---|
| GET | `/forecast/model` | Exact lead; research requires experimental=true |
| POST | `/predictions` | Multi-target, explicit-lead predictions |
| GET | `/models` | Registry, source/mode and eligibility |
| GET | `/models/metrics` | Filtered/paginated real metrics |
| GET | `/models/{version}/report` | Evaluation and naive comparisons |
| GET | `/models/{version}/predictions` | Explicit held-out backtest pairs |
| GET | `/models/{version}/explanations` | Genuine held-out/runtime SHAP |
| GET | `/models/{version}/monitoring` | Summary or honest unavailable state |
| POST | `/admin/training-jobs` | Authenticated idempotent queued training |
| GET | `/admin/training-runs` | Authenticated experiment status |
| PATCH | `/admin/models/{version}` | Authenticated promotion/retirement gates |

Default operational inference remains unavailable. External atmospheric forecasts retain separate identity.

Predicted AQI remains **null**: actual targets are instantaneous/provider samples, and sparse leads do not establish complete averaging windows. A conservative versioned CPCB Table 3.11 subset is implemented/tested, requiring compatible verified interval averages, common spatial support, a full 24-hour window and at least three supported pollutants including PM. Unsupported rounding/gas/severe-range cases are withheld. This is not a complete current official AQI engine.

## Database and verification

PostgreSQL 16.16 runs locally at `127.0.0.1:55433` using ignored private environment configuration. Migration `0005_ml_experiment_registry_and_monitoring` adds model details, prediction scores and monitoring runs. There are **35 domain tables plus Alembic metadata**. Full upgrade/downgrade-to-base/re-upgrade and consistency checks passed on a disposable migration database; development data was preserved.

- **112 pytest tests passed in 83.24 seconds**, with deprecations treated as errors; no warnings/skips. Coverage includes earlier phases, leakage/availability, chronological splits, real fitting, artifact tampering, provenance, APIs, worker jobs, promotion gates, monitoring and AQI eligibility. Synthetic test fixtures are isolated from production data.
- Ruff lint/format and dependency checks passed.
- Live API v0.4.0 returned **18 genuine research predictions** across three targets/six leads. Untrained lead 2 returned unavailable. Reports, backtests and runtime SHAP were verified.
- Production verification found no synthetic source seeds, station measurements, active operational models or AQI results. No later truth was available to score.
- [Live verification snapshot](phase4_live.json) preserves timestamped evidence; it is not an evergreen current reading.

## Run and review

From the repository root, with PostgreSQL running and private environment configured:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Swagger: <http://127.0.0.1:8000/docs>. [Backend setup](../backend_setup.md) covers database/environment/tests; [ML operations](../ml_pipeline.md) gives collect/export/train/predict/report/monitor/worker commands. Example IDs refer to this workspace. Configure any dedicated artifact signing key before training; key changes invalidate existing artifacts.

## Remaining tasks

- Obtain licensed measured station history with verified units, intervals and point-in-time availability; validate strict station-target models before operational review.
- Improve weak longer-lead forecasts through further data and validation-led experiments; validate uncertainty before exposing intervals.
- Verify complete current CPCB rules and eligible future averaging windows before serving predicted AQI.
- Accumulate later truth and distinct prediction origins for real monitoring/drift. No automatic retraining/promotion is enabled.
- LSTM remains optional and unimplemented pending stronger sequential data/infrastructure evidence.
- Phase 5 frontend foundation is now implemented. Broader workflows, deployment and delivery remain pending.

No Git staging/commit occurred. Review Phase 4 reports before authorizing the next phase.
