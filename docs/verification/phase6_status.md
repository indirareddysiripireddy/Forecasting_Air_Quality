# Development status

Updated: 2026-12-10 (Asia/Kolkata). **Phase 6 application integration completed and verified. Phase 7 has not started.** Useful existing files, real observations and research artifacts were preserved.

## Completed integration

The frontend connects to the real FastAPI v0.6.0 services through a trusted same-origin proxy. BACKEND_API_URL is server-only; the default upstream is http://127.0.0.1:8000. The normal preview is restored at <http://localhost:3000>.

- Dashboard/weather: real retained pollutant and weather responses, source type, sample/retrieval timestamps and freshness; bounded real-provider refresh when modelled data is absent/stale.
- Location explorer: real Indian city search/resolution, geographic selection, verified station metadata and data navigation. OSM attribution remains visible; no unsupported AQI marker is invented.
- Forecasting: actual external hourly/daily sample views and explicit research ML opt-in, exact leads and held-out comparisons.
- Model laboratory/history/insights: actual comparable metrics, historical UTC filters/local grouping, provenance CSV and stored SHAP explanations.
- Authentication: real registration/login/logout, HttpOnly refresh cookies, memory-only access tokens, single-flight refresh and one authenticated retry on expiry; ownership and roles enforced server-side.
- Profile/preferences: authenticated display-name editing and persisted theme, IANA event timezone and default location. Saved values restore after sign-in/reload; browser overrides are labelled separately.
- Alerts: authenticated owned create/edit/enable/disable/delete, retained genuine history and evidence-based in-app evaluation with locking, deduplication, freshness and cooldowns.
- Admin: protected system/queue status, ingestion/training logs, audit history, explicit idempotent job submission and real status/error reads.
- Types/states: generated OpenAPI TypeScript contracts, request timeout/cancellation, bounded safe-read retry, validation and loading/empty/error/stale/unavailable states.

Source identities remain separate: station observations, modelled estimates, third-party atmospheric forecasts and research predictions. No fake live values or runtime demo fixtures hide errors.

## Scientific and delivery boundaries

AQI remains null because the available samples do not satisfy verified concentration-window/methodology requirements. Saving an AQI alert creates a rule and conservative profile metadata only, never an index or a fictional event. The verified AQI-alert workflow correctly reports waiting and empty history.

Concentration alerts retain source/series/station kind, units, timestamps and quality. Known informational modelled/unit-conversion flags remain labelled; missing, stale, incompatible or provider-flagged evidence cannot trigger. A sent in-app delivery means persisted authenticated history, not external push/email. Email and browser push are not enabled.

Phase 4's 57 registered research models and 684 actual split metrics remain intact. No operational model is active. Long-lead weaknesses and station-ground-truth/point-in-time availability limitations remain visible. No models were automatically promoted or claimed newly trained in Phase 6.

## Verification results

- **128 backend pytest tests passed in 73.63 seconds**, no skips, with deprecations treated as errors.
- **24 frontend unit/API tests passed** across two files, including safe retries, mutation non-replay, rate limits, refresh, provenance and CSV.
- **Nine real-backend browser journeys passed** with genuine stored/retrieved environmental data and no mocked API payloads. These include all six requested workflows, persistent account/auth settings, protected admin operations and new-city retrieval.
- **Nine isolated desktop/mobile UI regressions passed**, using explicitly labelled test-only network fixtures for errors/empty states and keyboard behavior.
- Real admin ingestion/training job creation and status reads passed an additional focused verification. Real account persistence/sign-in/logout was reverified after the final session-scope fix.
- Strict TypeScript, ESLint without warnings, Prettier, production build, Ruff and dependency checks passed.
- Migration 0006 upgrade/schema check/downgrade-to-0005/re-upgrade/schema check passed on the disposable migration database. Development data was not downgraded.
- Real Open-Meteo AQ/weather refresh jobs both succeeded. A new Bengaluru selection in the isolated workflow database retrieved genuine estimates through the queue/worker path.
- Development verification found **zero workflow test identities, zero synthetic environmental sources and zero AQI results**. Test-created identities/rules remained in the isolated database.

All six requested workflows passed:

| Workflow | Actual outcome |
|---|---|
| Dashboard → city → air quality | Genuine pollutant/weather values and explicit modelled provenance |
| Forecast → pollutant → future points | Real external and research predictions, with limitations |
| ML analytics → compare | Actual LR/RF/XGBoost metrics and held-out plots |
| History → dates → CSV | Real filtered samples and provenance-preserving download |
| Create AQI alert → history | Rule persisted; eligible evidence unavailable, so no invented event |
| Explorer → real location → data | Real city resolution and available-data view |

Evidence: [Phase 6 verification](../verification/phase6_integration.json). Previous phase acceptance records are preserved in [Phase 5 status archive](../verification/phase5_status_record.md), [Phase 4 experiment reports](../reports/phase4/README.md) and their verification files.

## Files and database

New backend integration schemas/routes, alert services/evaluator, migration 0006 and guarded workflow utilities live under backend/. Generated contracts, refresh orchestration, alert manager, saved-preference forms and admin job forms live under frontend/. Full contracts and folder ownership are documented in [integration](../integration.md).

PostgreSQL 16.16 remains configured through the ignored private environment. There are 35 domain tables plus Alembic metadata. Migration 0006 adds alert soft deletion and a rule/time index; no scientific data or scores are seeded. Test databases are isolated; their accounts are not production users.

## Run

Start PostgreSQL, then use separate terminals from the repository root:

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

```powershell
cd frontend
npm ci
npm run dev
```

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.workers.ingestion
# Separate terminal for ongoing local in-app evaluation:
.\.venv\Scripts\python.exe -m app.workers.alerts
```

The normal local API, frontend, ingestion worker and in-app evaluator are running for this workspace. Temporary 3001/8001 workflow servers were stopped; their test database was preserved. [Integration documentation](../integration.md) provides generated-type, ML-worker and guarded workflow-test commands.

## Remaining work

- Review Phase 6 evidence before starting Phase 7. No broad Phase 7 performance/accessibility/security audit or optimization campaign has started.
- Obtain sufficiently long measured station history with verified availability and validate operational models before promotion.
- Verify complete official CPCB methodology and eligible windows before serving AQI/categories or personalised advisories.
- Implement verified-address/consent/provider support before enabling email/push; in-app history currently works.
- Broader user/role administration, owned saved-location collections, production distributed throttling and deployment remain pending.

No cloud deployment, external notification sending, Git staging/commit or useful-data deletion occurred.
