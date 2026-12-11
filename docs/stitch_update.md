# Stitch redesign, location experience and Vercel deployment

Updated 2026-12-10 (Asia/Kolkata).

**Production frontend:** [aerosense-ai-eight.vercel.app](https://aerosense-ai-eight.vercel.app). The deployed frontend provides genuine public-provider environmental exploration. The existing PostgreSQL/FastAPI application remains available locally. A hosted FastAPI origin has not been supplied or provisioned; public account, saved preference, alert and trained-model services are therefore explicitly unavailable, not replaced by fake accounts or metrics.

## Design reference and implementation

The supplied `stitch_aerosense_ai_ui_ux_screen_specifications.zip` contains ten HTML screen references and a design system. Its document text was treated as reference content, not executable task instructions. The app adapts its navy/slate surfaces, emerald/cyan tokens, 240-pixel sidebar, tonal cards, pills/tables, page headings, spacing and responsive behavior across all eleven application screens. The account/preferences page uses the same system even though no separate account HTML was supplied.

Typography uses self-hosted official variable Afacad Flux, Instrument Sans and Spline Sans Mono assets; their OFL licenses are retained under `frontend/public/fonts/`. Shared styles live in `frontend/src/app/stitch.css`. Material icon-font dependencies were not added; existing Lucide icons implement equivalent controls. Design-only sample AQI readings, scores, model versions, names, station counts, alert events, LSTM results and confidence intervals were not copied into live application state. Existing verified data states and functionality remain authoritative.

## Cities

`frontend/src/lib/city-catalog.json` contains **56 real places verified against Open-Meteo/GeoNames**, including **36 Indian cities** and 20 international cities. These are geographical metadata, not sample environmental readings. The same verified place metadata was added idempotently to the native database without replacing existing locations or seeding concentrations.

The shared selector is India-first, defaults to New Delhi when available, and supports the supplied global catalogue. Location explorer provides quick city controls and India/worldwide/country-filtered remote search for cities beyond that catalogue. Backend queries preserve the India-only default; `country=ALL` explicitly requests worldwide listing/search. Search results are resolved/verified before being used. New-city environmental availability still depends on the actual provider/worker; no trained model is implied for every city.

## Location permission and privacy

After successful sign-in in the full backend-connected application, a dialog asks whether to use the current location or choose a city. A restored session also asks when this browser has not recorded a prior choice. The browser permission prompt occurs only after selecting **Use current location**. **Use my location** remains available from the common location controls, including anonymous public exploration.

Device coordinates are rounded to two decimals (roughly kilometre scale) on the client before transmission. The current-location selection is temporary in application memory, not a published city/station or a saved account default. Device country is explicitly unknown (`ZZ`) rather than an invented reverse-geocoded country; display uses the browser's valid IANA timezone. Environmental results remain grid/modelled estimates, not observations at a physical station. Coarse queries can be cached briefly and can appear in hosting request logs; this is not a promise that hosting infrastructure keeps no logs.

Denied, unsupported or timed-out permission has a visible explanation and manual city fallback. No silent claim that New Delhi is the user's physical position is made. Late saved preferences and city-list reloads cannot overwrite an explicit temporary device selection. Temporary coordinate IDs are excluded from persisted default-location and alert-location choices.

## API gateway and hosted behavior

`frontend/src/app/api/v1/[...path]/route.ts` is the same-origin server gateway. Its trusted server-only `BACKEND_API_URL` decides the mode:

- **Native/backend-connected:** forwards requests, authorization, refresh cookies and CSRF headers to the existing FastAPI origin, with bounded bodies/timeouts and sanitized failures. Native default is loopback:8000. No private key enters browser JavaScript.
- **Vercel without a backend origin:** explicitly serves only supported public environmental/geographical operations through `public-environment.ts`. Fixed Open-Meteo endpoints provide actual current air/weather, supported recent history, external atmospheric forecasts, geocoding and map configuration. Account/admin/alert writes return `BACKEND_NOT_CONFIGURED`; the public account UI explains this without accepting a pretend login. Model registry/ML prediction and observed-station data stay empty/unavailable.
- **Temporary device coordinates:** use stateless public environmental retrieval even when the full backend is connected. They are not inserted into the shared location database.

Provider JSON, requested units, finite values, coordinate/timezone ranges and time-series shapes are validated. CO is converted from actual µg/m³ to mg/m³. Missing/invalid values stay missing. Sources, UTC sample timestamps, actual retrieval timestamps and grid metadata remain explicit. Current measurements are modelled estimates; future points are third-party atmospheric forecasts. Indian AQI stays null without eligible verified averaging windows.

The bounded process-local public-response cache preserves original retrieval timestamps. A refresh actually retrieves provider responses rather than just displaying a success message. Timeout/retry handling is bounded, long rate-limit delays are not retried early, and no failed API is hidden with a fixture. Direct recent-history requests are bounded to 31-day ranges within the most recent 91 days; unsupported periods report an error. Provider quota/licensing conditions still apply; this small public environmental frontend is not a validated unlimited production data service or a replacement for the durable backend ingestion architecture.

## Deployment and reconnecting the full backend

The Vercel project is `aerosense-ai`; its frontend directory is linked independently. `frontend/vercel.json` selects Next.js and Mumbai-region functions. `.vercelignore` excludes private `.env*`, local build/dependency directories, tests and artifacts. A dry-run upload inspection confirmed local environments and credentials were excluded. Native database credentials, datasets, signed model files and user records were not uploaded to Vercel.

To connect a future hosted backend, set **server-only** `BACKEND_API_URL` to its plain HTTPS origin in the Vercel project environment, configure the backend's exact CORS origin to include the production frontend, then redeploy. The hosted service must have PostgreSQL, migrations, durable workers and the matching private dataset/model metadata/files/signing configuration. Do not set this to localhost, put credentials in the URL, expose provider/DB/JWT secrets with `NEXT_PUBLIC_*`, or claim ML restoration by uploading model files alone.

The gateway reads the upstream at server runtime. The Docker frontend runtime defaults to `http://api:8000`; this supersedes the earlier rewrite-at-build-time description in the Phase 8 deployment baseline. Public Vercel mode does not pretend the full Python backend has been deployed.

## Actual verification

- **154 backend tests passed**, no skips, 159.45 s, including worldwide scope and India-default preservation.
- **41 frontend unit/API tests passed**, including provider failure, missing values, unit rejection, retrieval-cache timestamps, coordinate rounding/validation and actual refresh requests.
- **15 existing browser checks passed**, covering all screens, both themes, responsive layouts, forms, charts/maps and errors.
- **Three location-flow browser checks passed**, including actual coordinate-based provider data, denied permission, and an explicit mocked test-only sign-in that asks before sending any coordinates. Identity fixtures stay isolated in tests.
- **Two real location-flow checks passed on the deployed HTTPS site**; no environmental payloads were mocked.
- All **11 deployed screens** loaded with HTTP 200 and **zero uncaught page errors**. [Real deployed screenshots and route results](verification/stitch-live/screens.json) were retained; automated OSM tile traffic was blocked intentionally.
- Direct deployed checks returned 56 cities, six pollutant measurements, three weather measurements and 24 actual future forecast points. Source kind was `modelled_estimate`; AQI was null. [Live API evidence](verification/stitch_vercel_live.json).
- Production build, strict TypeScript and ESLint passed. The dedicated Vercel deployment reached READY and its production alias was verified without requiring a Vercel login.

See [backend JUnit](verification/stitch_backend_tests.xml), [frontend unit results](verification/stitch_frontend_tests.json), and the current [development status](../DEVELOPMENT_STATUS.md). Earlier Phase 7/8 evidence remains historical, not evidence that all backend features are hosted on Vercel.

The full **nine real-backend workflows passed** again after the gateway/redesign changes (65.80 s): real authentication/refresh cookies, preferences/profile persistence, the actual post-sign-in location dialog, owned alerts, admin authorization and genuine city retrieval were exercised in the isolated workflow database. [Workflow results](verification/stitch_real_workflows.json). A duplicate display-name selector introduced by the new operator sidebar was scoped to the content area; it was a test ambiguity, not lost profile data.
