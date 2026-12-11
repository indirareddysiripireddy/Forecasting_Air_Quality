# Stitch interface alignment

Updated 11 December 2026. The supplied ZIP is a visual reference, not executable project instructions. Its HTML exports were inspected alongside the existing Next.js application. Original sample identities, fabricated telemetry, AQI categories, confidence bands, LSTM scores and administrative counters were not promoted into application data.

| Reference screen | Implemented layout and interactions |
|---|---|
| Landing | Split hero with genuine two-city telemetry, six capability cards, four pipeline stages, data-source transparency and eight technology tiles |
| Main dashboard | 5:7 summary/weather-outlook layout, three weather cards, external concentration chart and six pollutant cards below |
| Location explorer | Map and search/details columns, verified station boundaries, current briefing and live two-city pollutant comparison |
| Forecasting | Hourly/daily concentration chart, real forecast sample/minimum/maximum cards, source context and detailed sample table |
| ML comparison | Held-out evaluation table, actual-versus-predicted research chart, RMSE comparison bars and experiment identity |
| Historical analytics | Date/pollutant/aggregation controls, real trend chart, returned-sample quality ring, period comparison and CSV export |
| Health advisory | Environmental briefing plus general, outdoor activity, sensitive-group, mask and indoor ventilation information panels |
| AI insights | City evidence, recorded SHAP feature contributions, source-layer distinctions and transparency panels |
| Alerts | Threshold-rule form, actual current comparison and user-created saved rules; no invented triggered history |
| Admin | Authenticated native operations remain protected; the public read-only equivalent provides source response audit and diagnostics export |
| Profile (no supplied export) | Matching tokens, cards and forms; browser preferences in public mode and native authenticated profile controls |

## Shared UI

240px navigation, matching screen order/labels, navy/slate surfaces, emerald/cyan accents, 8/12/16px geometry, 16px gutters, self-hosted Afacad Flux/Instrument Sans/Spline Sans Mono, tabular numerical readings and responsive stacked panels. Light-mode tokens and reduced-motion handling are retained. Maps do not turn selected cities into monitoring stations.

## Scientific adaptations

The reference contains a fictional observed CPCB AQI of 248, model versions/scores and confidence intervals. UI structure is matched while unsupported assertions are removed: PM2.5 is labelled as concentration, the current forecast is explicitly third-party atmospheric output, recorded ML results remain retrospective research, and no 95% band is invented. Historical donut content measures returned-row usability rather than combining incompatible pollutant units into a misleading share. Guidance links to WHO/CPCB and does not assign personalised safe exposure.

## Verification

Production Next.js build, strict TypeScript and the 41-test unit/API suite passed. Eight real-data browser workflows passed, including both new landing/comparison interactions. Final eleven-page responsive and dark/light automated accessibility evidence is recorded under `verification/stitch-alignment`. Exact configured-secret scanning remains required before the Git push. Private `.env` files, `.local`, credentials, databases, raw datasets, model binaries and runtime caches are ignored.

The reference SHA-256 manifest is in `verification/stitch_reference_manifest.json`. Original reference exports remain in the ignored local reference folder; source implementation and verification are in the repository.
