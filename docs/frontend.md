# Frontend application - Phases 5 and 6

Implemented with Next.js App Router, React, strict TypeScript, Tailwind CSS, Recharts, Leaflet/OpenStreetMap and Lucide. No runtime demo fixtures are enabled. Phase 6 now connects generated contracts, preferences, alert management and admin actions; see [integration](integration.md). Phase 7 testing and hardening are complete; see [actual results and release gates](testing.md). Phase 8 local deployment preparation and native checks are documented in the [deployment guide](deployment.md); container execution remains blocked by the absent engine.

## Run

From the repository root, start PostgreSQL and FastAPI using [backend setup](backend_setup.md). In another terminal:

```powershell
cd frontend
npm ci
# Optional: copy .env.example to .env.local and configure the trusted backend origin.
npm run dev
```

Open <http://localhost:3000>. Use localhost consistently for the configured backend trusted origin and refresh-cookie session. Default upstream is http://127.0.0.1:8000. BACKEND_API_URL is server-only and must be an HTTP(S) origin without credentials or a path. Next.js proxies /api/v1 to that fixed upstream; no database credential or signing key is exposed to the browser. Production hosting, domain/cookie policy and deployment hardening remain later work.

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm start
# With the frontend running and Microsoft Edge installed:
npx playwright test
```

## Structure

- src/app: eleven requested routes, root layout, loading/error/not-found boundaries and icon.
- src/components: application shell, providers, accessible shared controls/cards/states, charts and dynamically imported map.
- src/features: dashboard, explorer, forecasting, history, models, insights, health, account, alerts and administration.
- src/lib/types.ts: consumed aliases derived from generated FastAPI OpenAPI contracts in src/lib/generated; regenerate with npm run generate:api.
- src/lib/api.ts: same-origin typed services, structured errors, timeout, cancellation, pagination, memory-only bearer token and single-flight refresh.
- src/lib/data.ts: formatting, source-series separation, local-calendar sample aggregation and safe CSV export.
- tests: isolated test-only fixtures and API/data/browser verification. Production code imports no fixture.

## Routes and current behavior

| Route | Function |
|---|---|
| / | Designed public landing, platform navigation and atmospheric illustration; no fabricated live preview |
| /dashboard | Current pollutant/weather cards, source kind, timestamps, unavailable AQI and single-series history |
| /explore | Indian city search/resolution, selected geography, Leaflet map, verified station metadata/popups |
| /forecast | Separate external/research views, hourly samples, local daily sample means, explicit ML lead opt-in, held-out chart |
| /models | Same-dataset/scope test metrics for LR/RF/XGBoost, validation selection and actual held-out pairs |
| /analytics | UTC date filters, pollutant/source/spatial-series selection, hourly/daily/weekly/monthly sample trends and CSV |
| /health | Honest unavailable location-specific advisory, AQI eligibility explanation and official source links |
| /insights | Real stored SHAP explanations, limitations and actual provider/source transparency |
| /alerts | Owned alert creation/editing/disable/deletion, genuine event history and evaluation; in-app only |
| /account | Real sessions/profile editing and persisted account preferences, with separate browser overrides |
| /admin | Role-gated readiness/queue/audit reads, ingestion/training forms and real job status |

The broader Phase 1 navigation plan (comparison pages, nested administrative editors and consent workflows) remains future scope. No dead links are exposed for those routes.

## Presentation and scientific boundaries

Dark navy is the default; light mode uses the same layout with explicit design tokens. Emerald/cyan accents, responsive cards, mobile navigation, focus states, skip links and reduced-motion support are shared. Recharts plots have textual labels, units and timezone; tabular views provide inspectable values. Missing samples remain null; charts do not join different source/spatial series.

Working selections persist in this browser; authenticated users can explicitly save default location, theme and event-display timezone to their account. Source selection remains browser-local. Historical input dates use UTC boundaries and are clearly labelled; grouping uses the location timezone. Daily/weekly/monthly means describe available samples, not complete coverage or a derived AQI. CSV exports the selected raw series with provenance, periods, quality and spreadsheet-formula escaping.

External forecasts retain provider retrieval/issue times; unknown issue times remain unavailable. Research inference requires selecting the explicit opt-in tab. Only one trained lead is shown as a point; no interpolated hourly ML curve or confidence band is invented. Actual-versus-predicted charts are labelled historical held-out backtests against modelled targets, not real-time station validation.

Model metrics compare matching dataset, target, lead, location, target kind and evaluation mode. Negative R² remains visible. Latest trials per algorithm are displayed without reselecting algorithms on test performance. Model evaluation sample counts and lineage stay visible.

AQI and categories are unavailable because the current backend does not provide an eligible index. No AQI map marker or personalised health recommendation is invented. Map city markers are geography, not stations; station markers require persisted verified metadata. Basemap attribution is always visible. Automated browser tests block external tile traffic; no bulk download/prefetch is performed.

## Remaining unsupported workflows and states

In-app alert CRUD/history/evaluation, profile editing, persisted preferences, queue/audit reads and admin job creation are implemented in Phase 6. Email/push delivery, owned saved-location collections, verification/consent workflows and health-advisory generation remain unavailable. User/role administration and automatic model promotion are not exposed. Current limits are explained without deceptive actions; backend authorization remains authoritative.

Real session tokens remain in memory; HttpOnly refresh cookies restore sessions. Concurrent refreshes are deduplicated. Personal screens gate reads on authentication and admin screens gate reads on the real role. Loading, empty, unavailable, stale, API error, anonymous and forbidden states have explicit handling. Retry controls issue actual new requests. Responses from old resource keys are never rendered under a newly selected scope.

## Verification

Phase 6 additionally passed 128 backend tests, 24 frontend unit/API tests, nine real-backend workflows and nine isolated desktop/mobile regression journeys. The generated client uses TypeScript 5.9.3 to satisfy the OpenAPI generator peer contract. See [Phase 6 evidence](verification/phase6_integration.json).

See [development status](../DEVELOPMENT_STATUS.md) for actual completed checks and [Phase 5 verification](verification/phase5_frontend.json) for recorded results. Browser tests use explicitly labelled test-only network fixtures to exercise error/empty/auth states without seeding production data. Real API smoke verification is recorded separately. These checks do not claim a full accessibility audit or final production integration.


## Phase 7 verification

Twenty-eight frontend unit/API tests, fifteen isolated browser regressions and nine genuine-data workflow tests passed. Eleven pages passed automated accessibility checks in both themes and overflow checks at phone/tablet/desktop widths; populated real forecast/model/history pages were also audited. Light-theme contrast, accessible map/account/logo names, keyboard station activation and denied-storage handling were fixed. The client coalesces concurrent safe reads, caches only static map configuration for one minute and memoizes historical transformations. Manual assistive-device, cross-browser and concurrent-load checks remain release gates; see [scope and actual evidence](testing.md).
