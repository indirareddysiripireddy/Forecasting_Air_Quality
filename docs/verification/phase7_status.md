# Development status

Updated: 2026-12-10 (Asia/Kolkata). **Phase 7 application testing and fixes completed. Phase 8 has not started.** Existing useful files, genuine environmental records and research artifacts were preserved.

## Actual verification results

| Check | Actual result |
|---|---|
| Complete backend pytest suite | **147 passed**, no skips, 116.56 seconds; PostgreSQL enabled, deprecations treated as errors |
| REST API coverage | **45/45 operations** exercised with successful responses, plus validation/auth/error cases |
| Frontend unit/API tests | **28 passed**, two test files |
| Isolated browser suite | **15 passed**, including all 11 pages, navigation, forms, maps, failures, mobile keyboard behavior and blocked storage |
| Real frontend/backend workflows | **9 passed in 48.8 seconds**, including all six requested journeys and account/admin/new-city retrieval |
| Automated accessibility | Zero violations on 11 pages in both themes and on real populated forecast/model/history charts |
| Responsive layouts | All 11 pages at 360, 768 and 1440 pixels: no horizontal document overflow |
| Database migrations | 0007 upgrade, disposable downgrade to 0006, re-upgrade and metadata consistency passed |
| Real external availability | Open-Meteo air quality and weather both HTTP 200 |
| Dependency audits | npm audit and isolated pip-audit: zero known vulnerabilities |
| Build/static checks | Optimized Next.js build, strict TypeScript, ESLint without warnings, Prettier, Ruff and pip dependency checks passed |

The [machine-readable summary](../verification/phase7_summary.json) cross-checks retained results. The full [Phase 7 report](../testing.md) explains scope, commands, actual evidence and limitations. [Backend JUnit](../verification/phase7_backend_tests.xml) and [endpoint matrix](../verification/phase7_endpoint_coverage.json) are retained. Test fixtures remain confined to isolated databases/browser interception; production application code contains no runtime demo values.

## Issues fixed

- Added bounded request bodies before JSON parsing, including streamed requests, and bounded concurrent authentication work. Structured failures retain safe headers/CORS behavior.
- Unified provider quality rejection across public measurements, alerts, ML cleaning and predicted AQI. Raw evidence is retained, while invalid/unknown flagged values are withheld. Unknown averaging semantics are no longer described as verified averages.
- Excluded corrections whose retrieval timestamp is in the future. Missing latest corrections remain missing rather than reviving older values.
- Rejected invalid hourly concentrations before AQI aggregation; valid-looking means cannot hide negative/non-finite inputs.
- Replaced expensive current-history ranking with indexed per-series latest-row retrieval. Added migration 0007 without data seeds/deletion and verified bounded eager query loading.
- Deduplicated simultaneous identical safe client reads within authentication scope; kept mutations/cancellation independent and added a one-minute static map-config cache. Historical transformations are memoized and reuse timezone formatters.
- Corrected logo/account accessible names, map marker labels/keyboard activation and light-theme contrast. Escaped malicious station test names remain inert. Denied browser storage no longer breaks API/auth initialization.
- Corrected a real-workflow test's stale-input assumption by retrieving genuine provider data before expecting ML output. Freshness/leakage checks were preserved.

## Performance evidence

Twelve warm real-data query samples showed current air-quality median **106.56 → 6.71 ms**, and current weather **57.81 → 7.02 ms**. Seven-day history median remained approximately 22 ms and is not claimed as improved. [Full plans and limits](../testing.md#measured-optimization) distinguish local microbenchmarks from production load testing.

## Preserved scientific boundaries and release blockers

No unresolved critical/high application defect was found in the completed checks. This does not establish production readiness or independent security certification. The following boundaries are explicit:

- **Official AQI:** eligible CPCB concentration windows and the complete verified methodology are still unavailable. Current/predicted AQI stays null where requirements are unmet; AQI alert evaluation correctly waits and shows genuine empty history.
- **ML:** 57 existing research models and 684 real evaluation metrics remain intact; no operational model is active. Ground-truth station accuracy, historical point-in-time availability and operational promotion remain unverified. Phase 7 test fits do not create production training claims.
- **Providers:** OpenAQ requires configured access; CPCB requires an authorized interface/dataset and verified manifest. Modelled Open-Meteo estimates remain separate from observed measurements and atmospheric forecasts.
- **Delivery/accounts:** alerts support authenticated in-app history. Email/push, verified-address/consent and password recovery are not enabled.
- **Production security/operations:** trusted ingress/distributed limiting, HTTPS/private database/secrets, backup/restore and restart/rollback verification must pass before public/multi-instance release. Current rate/auth capacity limits are process-local. Concurrent-load SLOs, manual screen-reader testing and Safari/Firefox coverage remain unestablished.

## Current local environment

The tested optimized frontend is restored at [localhost:3000](http://localhost:3000); the normal FastAPI backend is at [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Environmental ingestion and in-app alert workers use the normal development database. Temporary workflow services on ports 3001/8001 were stopped. Private credentials remain in ignored configuration. Development data checks and the exact served/generated contract comparison are recorded [here](../verification/phase7_restored_environment.json).

The frontend uses `npm run start` for this optimized preview; use `npm run dev` after stopping it when editing. API contract/package versions remain 0.6.0 because Phase 7 hardens the existing interface rather than adding a new versioned API.

## Next phase

Review [testing and release gates](../testing.md#outstanding-release-gates) before authorizing Phase 8. No hosting, deployment, container provisioning or public release has been started. Earlier integration details remain in the [Phase 6 status archive](../verification/phase6_status.md) and [integration guide](../integration.md).
