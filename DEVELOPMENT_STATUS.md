# Development status

Updated 2026-12-11 (Asia/Kolkata).

## Live account backend connected

The public frontend now connects to **https://aerosense-api.vercel.app**, backed by a dedicated **Neon PostgreSQL database in the same Vercel account as the website**. No Render resources were created. Registration/sign-in, Secure HttpOnly session restoration, cloud profile/preferences, owned alert management/evaluation/history and logout are deployed. The prior public-provider/browser-only limitations below are historical and superseded for these features. [Deployment details](docs/live_backend.md).

The lightweight hosted API preserves production settings and database TLS verification, with bounded genuine provider ingestion instead of a long-lived worker. Migration 0008 fixes the historical mojibake alert-unit constraint that fresh databases exposed. Alerts are checked every minute while the Alerts page is visible and on Evaluate now; email/push/closed-page continuous monitoring remain unconfigured. Native ML training/inference remains separate; published research reports stay explicitly historical.

Latest checks: 154 backend tests passed after the corrective migration; 41 frontend unit/API tests passed; the live account lifecycle browser workflow passed, and a genuine ozone crossing produced one deduplicated in-app event. Four verification-only accounts were removed; unrelated users were untouched. Private verification evidence is retained locally under the ignored `docs/verification/live_*` paths and is not published.

## Stitch layout alignment and GitHub publication

The supplied ten screen exports were compared against each application screen. The shared shell/navigation, split landing hero with real telemetry, six capability cards, pipeline/source/stack sections, dashboard summary/weather/outlook hierarchy, city comparison, RMSE bars, historical quality ring and five health-guidance panels now follow the references. The eleventh profile screen follows the shared design system. Reference mock data and unsupported AQI/ML/uncertainty claims remain excluded. [Detailed mapping](docs/stitch_alignment.md).

Latest checks: production build, strict TypeScript, 41 unit/API tests and eight real-provider browser workflows passed. Final dark/light/responsive evidence is in `docs/verification/stitch-alignment/report.json`. Backend behaviour was not changed; previous backend results below are historical. Git publication preserves the original remote main commit and excludes ignored private runtime/configuration/artifact files.

## Public section completion update

All eleven screens now have useful content and working actions in public-provider mode. Dashboard/explorer/health/insights use actual current air/weather and external forecast data. Historical analytics retains real history and CSV export. The model comparison publishes **six existing New Delhi +24h experiments** (PM2.5/PM10 × Linear Regression/Random Forest/XGBoost), **24 recorded test metrics**, held-out prediction charts and SHAP explanations, explicitly as a **historical research snapshot exported 10 December 2026**, not live inference or station validation.

Public alerts now offer browser-saved concentration rules with on-demand evaluation against real estimates, reload persistence and deletion. Public preferences provide home-city persistence, appearance controls, device location and local-settings removal. The public operations page reports actual provider response timestamps/values and exports diagnostics JSON without granting administrative access. Dashboard emphasis is an actual PM2.5 concentration rather than an empty AQI gauge; no fabricated index is substituted.

Latest verification: **41 unit/API tests passed**, **six real-provider browser workflows passed locally and again on the published HTTPS deployment**, and **11/11 pages returned 200 with zero uncaught browser errors, no desktop/mobile horizontal overflow, and zero automated WCAG A/AA findings**. Production build, TypeScript, ESLint and exact configured-secret scan passed. See [public section implementation](docs/public_sections.md) and [page evidence](docs/verification/public-sections/report.json). Earlier backend counts below belong to the preceding verification run; no backend feature change or rerun is implied.

Limits remain explicit: browser alerts are not background delivery; browser preferences are not authenticated/cloud accounts; public operations is read-only; published ML reports are not hosted inference; AQI and station observations remain withheld without eligible evidence. Native authenticated backend features are preserved.

## Current published frontend

**Live: [aerosense-ai-eight.vercel.app](https://aerosense-ai-eight.vercel.app).** All eleven application screens adapt the supplied Stitch design system. The public frontend serves genuine environmental/geographical data without an account. Full account/preferences/alert/admin/trained-ML services still require a hosted FastAPI backend; they are preserved locally and explicitly unavailable in public-provider mode. No backend/database/model deployment is implied by the Vercel frontend publication.

- Shared Stitch navy/slate and light tokens, emerald/cyan accents, self-hosted variable typography, sidebar/operator card, responsive cards/tables/charts and screen-specific headings.
- **56 verified GeoNames/Open-Meteo cities**, including **36 Indian cities**, plus worldwide remote search and country filtering. Native metadata was added idempotently; no environmental readings were seeded.
- Explicit location explanation after backend-connected sign-in, with browser permission only after choosing Use current location. Use my location also works anonymously on Vercel. Denied/timeout/unsupported cases keep manual city selection usable.
- Device coordinates are rounded before transmission and kept as a temporary selection, not a shared database location or verified monitoring station. Saved preferences and city-list reloads cannot override an explicit device selection. Coarse provider queries may be cached/logged by infrastructure; precise coordinates are not published as station metadata.
- Same-origin Next.js gateway proxies the full backend when a trusted server-only BACKEND_API_URL is configured. On Vercel without it, real public providers supply current AQ/weather, supported recent history and external forecasts; missing/private/ML/observed data is not fabricated.
- Private environment files, native credentials, datasets/models and test artifacts were excluded from the Vercel upload. Signed native research artifacts and existing accounts were preserved.

## Actual checks

| Check | Actual result |
|---|---|
| Backend pytest with PostgreSQL | **154 passed**, 0 failures/skips, 159.45 s |
| Frontend unit/API tests | **41 passed**, 0 failed |
| Existing UI/accessibility/responsive suite | **15 passed**, covering all eleven screens and both themes |
| Location flows | **Three passed**: real coordinate results, denied permission, explicit sign-in explanation/no coordinates before consent |
| Deployed HTTPS location flows | **Two passed**, with genuine environmental responses |
| Full real-backend workflows | **Nine passed** again through the new gateway, including actual post-login location dialog, cookies, preferences, alerts, admin and city retrieval |
| Deployed screens | **11/11 HTTP 200**, zero uncaught page errors; screenshots retained |
| Live public API | 56 cities, six pollutant measurements, three weather measurements and 24 real future forecast points verified; modelled provenance, null AQI |
| Build/static checks | Production Next.js build, strict TypeScript, ESLint, formatting and Ruff passed |
| Secret exposure | Configured native/Docker/Vercel local secret scan found no matches in source/docs/public assets |

See [Stitch/Vercel update and limitations](docs/stitch_update.md), [live response evidence](docs/verification/stitch_vercel_live.json), [screenshots/route checks](docs/verification/stitch-live/screens.json), [backend JUnit](docs/verification/stitch_backend_tests.xml), [frontend tests](docs/verification/stitch_frontend_tests.json) and [full workflows](docs/verification/stitch_real_workflows.json).

## What remains unhosted or scientifically unavailable

Public login, persisted preferences/alerts/admin and trained-model services need an HTTPS FastAPI origin with PostgreSQL, workers and matching private model/data/signing configuration. Set server-only BACKEND_API_URL and exact backend CORS origins, then redeploy. No fake login, sample model score or fictional alert makes these appear connected.

Official CPCB AQI eligibility/full methodology, operational station-ground-truth validation, authorized OpenAQ/CPCB coverage, external delivery/consent/recovery and production distributed/backup/load/assistive-device checks remain outstanding. The current environmental frontend returns no AQI category without eligible data and never treats atmospheric output as a measured station reading. Native research models remain unpromoted.

The normal local frontend is retained at localhost:3000 with the native API/worker configuration. Temporary workflow services are stopped after verification. Docker configuration from Phase 8 remains available, but Docker image/container execution is still unverified because no engine is installed. The new server gateway reads its backend origin at runtime; the Docker frontend runtime defaults to http://api:8000.

Historical phase records are preserved: [Phase 8 status](docs/verification/phase8_status.md), [completion report](docs/project_completion_report.md), and earlier verification. Those historical no-public-deployment statements predate this explicit Vercel publication. No existing account was automatically promoted, no useful data deleted and no Git commit is claimed.
