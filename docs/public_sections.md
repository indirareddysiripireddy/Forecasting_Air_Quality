> Live update, 11 December 2026: accounts, saved preferences and in-app alerts now use the hosted FastAPI service and dedicated Neon PostgreSQL database in the existing Vercel account. Prior browser-only/unhosted statements below are historical for those features. [Current deployment and limitations](live_backend.md).

# Public website sections

Updated 10 December 2026. Public URL: https://aerosense-ai-eight.vercel.app

## Available experiences

| Section | Actual content and actions |
|---|---|
| Landing | Designed product overview and working navigation |
| Dashboard | Current modelled pollutant concentrations, weather, historical chart, timestamps and attribution |
| Explorer | 56 verified cities, worldwide remote search, OpenStreetMap geography, current briefing and forecast |
| Forecast | Third-party atmospheric hourly/daily concentration outlook; link to published ML reports |
| Models | Six real recorded New Delhi +24h experiments, 24 held-out test metrics, algorithm selection and backtest charts |
| Historical analytics | Real supported provider history, filters, aggregation and CSV export |
| Health | Current environmental context, external forecast, interpretation boundaries and official guidance links |
| Insights | Current city evidence and published New Delhi SHAP explanations; no invented causal claims |
| Alerts | User-created browser concentration rules, saved locally, checked on demand, removable |
| Profile/preferences | Browser home city, theme, explicit device location and local settings reset |
| Operations | Public provider diagnostics, timestamp/value audit and JSON export |

## Research provenance

`frontend/src/lib/research-snapshot.json` was exported from the running native FastAPI public model/report endpoints. It contains only public read-schema experiment metadata, recorded test metrics, held-out prediction pairs and SHAP output. No accounts, model binaries, training files, credentials or internal artifact paths are included. It represents New Delhi retrospective research against modelled targets, not station-ground-truth accuracy. Poor and negative scores are retained. Published reports do not update with the selected city or provide live inference. UI labels and API warnings preserve this distinction; only supported published pollutants and +24h lead are offered in public mode.

## Browser tools and privacy

Alert rules are never seeded. Users choose their pollutant/threshold/location; comparisons use current modelled estimates only for the selected city. Other-city rules say to select their city before checking. There is no background evaluation, email, push, notification history or account synchronisation in this browser tool. Browser privacy restrictions can prevent durable storage. The native authenticated alert system remains unchanged.

Home city and theme are browser preferences, not a cloud profile. Device coordinates are rounded before sending and are not saved as a home city. Coarse environmental query URLs may be logged/cached by providers or infrastructure. Clearing local settings removes the browser watchlist and saved home-city default; currently selected context remains usable.

The public operations view exposes only public environmental responses and deployment capability information. It does not bypass native administrator authorisation.

## Verification

- Frontend unit/API suite: 41 passed.
- Real public-provider browser workflows: six passed locally and six passed again on the published HTTPS URL, covering research/backtests/SHAP, browser rule persistence/deletion, home-city/theme, actual provider diagnostics export, GPS and denied-permission fallback.
- All eleven pages: HTTP 200, zero uncaught browser errors, no desktop/mobile horizontal overflow, zero automated WCAG A/AA findings. This is not a claim of exhaustive manual accessibility conformance.
- Production build, strict TypeScript, ESLint and configured exact-secret scan passed.
- [Page verification and screenshots](verification/public-sections/report.json).

## Remaining infrastructure boundaries

Hosted authenticated accounts, synchronised preferences, private alert delivery, ingestion workers, private administrator actions and live ML inference still require a publicly hosted native backend/database/worker configuration. No placeholder identity, alert event, AQI, monitoring station, model metric or environmental concentration was invented to disguise these limits. Real data is shown when available; upstream outages remain errors with retry actions.

Deployment: `dpl_DDKTesifyZeZJQj4TZC8yahhwDiG` reached READY and was aliased to the public production URL. [Actual HTTPS workflow results](verification/public_sections_live_workflows.json), [unit results](verification/public_sections_frontend_tests.json), and [deployment record](verification/public_sections_deployment.json).
