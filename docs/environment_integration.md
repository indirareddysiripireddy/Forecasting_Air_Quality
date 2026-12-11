# Phase 3 environmental integration

This implementation retrieves and stores real external environmental data. It does not train or run AeroSense ML models. No synthetic production seeds or fallback readings exist. CPCB AQI remains null until the official-rule engine is separately implemented and verified.

## Verified capabilities

| Provider | Implementation | Live verification and limitations |
|---|---|---|
| Open-Meteo Air Quality | Global CAMS grid estimates and external forecasts; recent history | Real New Delhi payloads fetched, normalized, stored and served through the API. Past model output remains modelled, not station ground truth. |
| Open-Meteo Weather | Hourly temperature, humidity and wind; external forecasts and recent history | Real New Delhi retrieval/storage verified. Best-match weather model identity and issue time are not supplied by the endpoint; neither is invented. |
| Open-Meteo Historical Weather | Explicit date-range reanalysis backfills | A real 2026-12-01 New Delhi request was stored as modelled history. Reanalysis is not an archived operational forecast or observed weather. |
| OpenAQ v3 | Station discovery, sensor-level hourly means, bounded pagination and historical chunks | Requires `OPENAQ_API_KEY`. No key is configured in this workspace, so live OpenAQ data was not retrieved. Synthetic test fixtures verify adapter behavior only. |
| CPCB | Official CSV exports with verified manifest; conditional official OGD API adapter | Requires verified concentration semantics/units/rights plus an official export or API key. Neither is configured. No CPCB observations are claimed. |
| OpenStreetMap | Configurable basemap metadata, required attribution/policy and verified-station GeoJSON | Map-ready backend functionality; no frontend map is built in this phase. City search/resolution uses Open-Meteo/GeoNames, not public Nominatim. |

Provider reference links and attribution requirements remain in [data_sources.md](data_sources.md). Machine-readable real verification evidence is in [verification/phase3_live.json](verification/phase3_live.json); it contains counts and provenance, not credentials or fictional measurements.

## Semantics and storage

Three data kinds are explicit:

1. `station_observation`: verified provider station/sensor measurements (OpenAQ or an approved official CPCB export).
2. `modelled_estimate`: current/past grid values or reanalysis. The observation tables may hold these records, but each series retains its kind and has no fabricated station ID.
3. `external_forecast`: future atmospheric/weather model values. These live in forecast runs/records with external source identity and no AeroSense model version.

Every stored sample includes valid/observation time, actual retrieval time, returned coordinates, canonical and original units, data-quality flags, source/series identity and raw-payload lineage. Unknown numerical fields stay null; invalid fields are quarantined with a reason. Non-finite numbers, negative pollutant concentrations, humidity outside 0–100, unknown units, invalid coordinates and malformed time axes are rejected. Real pollution spikes are not clipped merely for being high. CO µg/m³ is converted to mg/m³; wind km/h can be converted to m/s. Gas ppm/ppb is rejected without verified physical conversion assumptions.

`observed_at` identifies the provider's sample timestamp; for modelled series it is a valid time, not evidence of a sensor observation. Point samples use a one-microsecond database period solely to satisfy the existing nonempty-range representation. `timestamp_semantics=instantaneous` and quality flags explicitly prevent interpreting that range as a measured hourly average or an AQI averaging window. OpenAQ `/hours` retains its actual reported interval. CPCB exports without verified averaging periods are labelled `provider_timestamp_unknown` and are not eligible AQI inputs.

Grid coordinates are the returned provider coordinates, independently retained per record; they may differ from the requested city coordinates. Stations are created only from verified station metadata. A station already assigned to another saved location is not silently moved; that conflict is quarantined. There are currently no real station records in this workspace.

Open-Meteo does not provide a reliable issue timestamp for these endpoint responses. External `issued_at` and feature cutoff remain null. `available_at`/`retrieved_at` record actual retrieval; horizon labels are measured from retrieval, explicitly not from an invented source issuance. A cached forecast keeps its original data kind and retrieval timestamp even after wall-clock time passes. A later request's past grid samples remain modelled estimates; stored forecast vintages are never reclassified as observations.

## Reliability and idempotency

- HTTPX clients use configured timeouts, at most three attempts by default and bounded exponential backoff with jitter. Only transport/timeouts, 429 and 5xx are retryable; auth failures and invalid schemas are not retried.
- Retry-After seconds/dates are honored. Long waits return a typed rate-limit/cooldown failure instead of retrying early. PostgreSQL reservations share spacing across API and worker processes; repeated failures open a cooldown.
- PostgreSQL caches valid JSON/schema responses for 15 minutes by default; geocoding uses one day. Expired entries are cleaned and cache size is bounded to 5,000 entries. Keys hash request identity and credentials; request secrets/URLs are not persisted in cache identity columns or application logs. Invalid JSON/schema and HTTP failures are not cached as successful responses.
- Cached data retains original fetch timestamps, and no stale-cache fallback is silently presented as fresh. Per-field validation can still reject/quarantine bad values inside an otherwise structurally valid payload.
- Ingestion creates durable running/succeeded/partial/failed logs with counts, cache status, payload hashes and error codes. Source payload JSON is stored with its checksum in PostgreSQL; larger object-storage retention is future operational work.
- A provider/location advisory transaction lock serializes writes after network retrieval. Identical sample revisions are skipped; corrected values/quality append revisions. Stable forecast run keys plus unique per-run points prevent duplicate cached forecasts while preserving genuinely different retrieval vintages.
- HTTP admin actions enqueue durable jobs rather than performing ingestion inside requests. Workers claim with SKIP LOCKED, use leases/heartbeats, recover expired work and dead-letter exhausted or non-retryable jobs. The opt-in scheduler deduplicates refresh jobs per provider/location/time slot.

Caching, spacing and cooldown support are not an unlimited provider usage entitlement. Configure schedules to meet the applicable access tier and aggregate deployment quota. Open-Meteo public endpoints are configured for this academic/non-commercial project; commercial endpoint/key support is not implemented. OpenAQ additionally applies account-wide quotas.

## Commands

Run from the repository root with the configured local PostgreSQL server running:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.data_ingestion.cli --search 'New Delhi' --country IN
.\.venv\Scripts\python.exe -m app.data_ingestion.cli --resolve-id 1261481
```

`1261481` was returned by the real geocoder for New Delhi during verification. Resolve prints the saved UUID. This workspace's verified UUID is `2182beeb-216e-4664-9610-bfd1854fcd09`; other databases receive their own UUID.

```powershell
$locationId = '2182beeb-216e-4664-9610-bfd1854fcd09'
.\.venv\Scripts\python.exe -m app.data_ingestion.cli --location-id $locationId --provider open_meteo_air_quality --past-days 1 --forecast-hours 72
.\.venv\Scripts\python.exe -m app.data_ingestion.cli --location-id $locationId --provider open_meteo_weather --past-days 1 --forecast-hours 72
.\.venv\Scripts\python.exe -m app.data_ingestion.cli --location-id $locationId --provider open_meteo_weather_archive --start 2026-12-01 --end 2026-12-01
```

Historical chunks are at most 31 days inclusive. Recent AQ/weather history is limited to the provider's supported recent window (adapter cap 92 days). Reanalysis requires explicit dates ending at least five days ago. OpenAQ history depends on actual station/sensor coverage. CPCB live snapshots do not prove historical coverage; use a verified official export for historical ingestion.

Optional durable processing, started explicitly by the operator in separate terminals:

```powershell
# Enqueue this slot once; omit --once to keep the scheduler running.
.\.venv\Scripts\python.exe -m app.workers.scheduler --location-id $locationId --interval-seconds 3600 --once
# Consume one job; omit --once to keep polling the durable queue.
.\.venv\Scripts\python.exe -m app.workers.ingestion --once
```

The default scheduler providers are Open-Meteo AQ and weather. No recurring scheduler was left running by this phase. Retrying a failed source never substitutes another semantic kind. Use the source/log endpoints to inspect failures.

## API additions

All routes use `/api/v1` and typed envelopes; Swagger at `/docs` is the current executable contract.

| Route | Behavior |
|---|---|
| GET `/locations/search?q=New Delhi&country=IN` | Explicit remote city search with attribution and caching |
| POST `/locations/resolve` | Body `provider_id`; verifies upstream metadata and idempotently saves the location |
| GET `/sources` | Capabilities, configuration state, latest ingestion outcome and failure code |
| GET `/forecast/hourly` | Location, pollutant/weather variable and horizon; only external forecasts, explicit incomplete/stale coverage |
| GET `/weather/history` | Location, variable, source_kind, start/end and cursor pagination |
| GET `/geography/map-config` | OSM tile URL, attribution and usage-policy metadata; no tile proxy/prefetch |
| GET `/geography/stations.geojson` | Saved verified monitoring stations only, with no invented AQI |
| POST `/admin/ingestion-jobs` | Admin JWT plus Idempotency-Key; validates and enqueues provider/location/date request |
| GET `/admin/jobs/{job_id}` | Admin job state/attempts/error code |
| GET `/admin/ingestion-status` | Admin paginated durable ingestion logs |

Existing `/air-quality/current` and `/air-quality/history` now expose persisted real-provider output. Their default kind remains `station_observation`. Select `source_kind=modelled_estimate` explicitly to view Open-Meteo grid values. No automatic switch disguises absent station data.

Example for the running local API:

<http://127.0.0.1:8000/api/v1/air-quality/current?location_id=2182beeb-216e-4664-9610-bfd1854fcd09&source_kind=modelled_estimate>

The CLI is a trusted local operator command. Web ingestion is admin-only; normal registration cannot grant itself administrator privileges. No credentials appear in these example commands.

## CPCB setup gate

[cpcb_manifest.example.json](cpcb_manifest.example.json) is deliberately disabled configuration, not a dataset or a license assertion. To configure an actually authorized official export, set `CPCB_DATASET_PATH` and `CPCB_MANIFEST_PATH` privately. The manifest must identify the exact official source URL, actual license, verified rights, `value_semantics=concentration`, timezone, column mapping, pollutant-specific documented units and verified averaging period if available. ISO timestamps with offsets are preferred; a documented `timestamp_format` can parse an official export.

Do not mark the template verified without evidence. In particular, do not map OGD `pollutant_avg` into concentration unless the official dataset documentation establishes its semantics and units; the displayed AQI resource alone does not establish that. The optional OGD adapter also requires `CPCB_API_KEY`, uses only the fixed official endpoint, retains responses and limits pagination. There is no unofficial CPCB scraper or authentication bypass.

## OpenStreetMap obligations

The map configuration links the [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) and [copyright/attribution](https://www.openstreetmap.org/copyright). A future frontend must display attribution, preserve required request identification/referrer, respect tile caching headers and avoid bulk downloads or prefetch. Use an appropriately hosted tile provider for scale. Geocoding does not call public Nominatim; no generic public Nominatim lookup service is generated.

## Verification and remaining scope

The full pytest suite uses synthetic HTTP fixtures in test code and PostgreSQL transaction isolation. Real provider verification is separate and recorded in the evidence JSON. The tests cover successful/missing/invalid responses, unknown units, invalid timestamps/coordinates, timeout/HTTP/rate-limit handling, persistent cache identity/expiry, revisions, provenance, ownership, durable jobs and scheduler idempotency.

No AeroSense models, training metrics, SHAP output, health advice or ML predictions are implemented here. AQI computation remains unavailable, and OpenAQ/CPCB live observations remain pending credentials/source evidence. Stop before Phase 4.
