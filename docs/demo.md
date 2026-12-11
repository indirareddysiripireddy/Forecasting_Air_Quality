# Demonstration script

Use the [local deployment guide](deployment.md) first. A fresh database has no environmental data or models; it must retrieve/train genuine inputs before a populated demonstration. The existing verified native workspace has real retained Open-Meteo history and research artifacts. No demo switch inserts fake readings.

## Before presenting

1. Start PostgreSQL, migrate, start the API, ingestion/ML/alert workers and optimized frontend. Confirm `/api/v1/health/ready` through the same-origin frontend proxy. Native preview: `http://localhost:3000`; API: `http://127.0.0.1:8000/docs`.
2. Resolve/select New Delhi or another supported Indian city. Retrieve recent real estimates and external forecasts; wait for actual ingestion success. Check sample/retrieval time and source state. If the provider is down, show the failure rather than using a fixture.
3. Confirm available model versions/leads and recent input history. Existing research models require explicit opt-in. A new installation needs the real collection/export/training steps in the deployment guide; leave insufficient data visible if eligibility is not met.
4. Use a real locally registered account for profile/alerts. For admin demonstration, explicitly promote that account with the trusted local operator command and reload. No default credentials exist.

## Walkthrough

| Step | What to demonstrate | Expected honest behavior |
|---|---|---|
| Landing → dashboard | Choose an Indian city; inspect PM2.5/PM10/gases, temperature/humidity/wind | Values come from retained real retrievals with units, source kind and timestamps; AQI can remain unavailable |
| Location explorer | Search/select another real city and inspect map coverage | OSM attribution; city marker is geography; station markers appear only for verified metadata; offline tiles show an error |
| Forecast | Select PM10; show external hourly/daily sample trends, then research opt-in and a trained lead | Third-party forecast and locally trained ML point remain separate; untrained lead/stale lags report unavailable |
| Model laboratory | Select matching target/lead/dataset, compare LR/RF/XGBoost, inspect held-out pairs | Actual MAE/RMSE/R² and negative scores are retained; modelled-target backtests are not station validation |
| History | Choose an available UTC date range, pollutant and source; group daily/weekly/monthly; export CSV | CSV preserves raw period/provenance/quality; gaps and sample completeness remain visible |
| Insights/health | Inspect actual stored SHAP contributions and source status | No invented narrative or AQI-based personal medical recommendation |
| Account | Register/sign in, save profile/theme/IANA timezone/default city, reload, sign out/in | Saved preferences persist; invalid timezone/email/password is rejected; refresh tokens stay HttpOnly |
| Alerts | Create/edit/disable an owned AQI rule; evaluate and open history | Without eligible indices, shows waiting and no triggered events; no pretend email/push |
| Admin | Show non-admin protection, queue/audit/ingestion/training status; submit an explicit idempotent job | Server enforces role; actual queued/running/succeeded/failed states, not a toast pretending completion |

For this workspace, real historical samples include November 2026, as recorded in the experiment reports. Choose dates from the available dataset instead of assuming every city has identical history. Keep research limitations visible while explaining the scientific project title.

## Failure demonstrations

Use an empty observed-station source selection to show the honest no-data state. Enter an invalid account timezone to show form validation. Present unavailable AQI and waiting alerts as deliberate scientific safeguards. Real provider/DB outages must stay explicit; do not modify production values or credentials to manufacture a demonstration. Automated tests exercise controlled outages using clearly labelled isolated fixtures.

## Finish and evidence

Stop foreground native commands with Ctrl+C. Compose `stop`/`down` retains named volumes; do not use `down -v`. Keep private credentials/artifacts out of screenshots and Git. Review the [completion report](project_completion_report.md), [Phase 7 tests](testing.md) and [Phase 8 verification summary](verification/phase8_summary.json). Container execution remains unverified on this machine until an engine is installed and the build/start checks actually pass.
