> Current implemented contract: [45-operation API reference](api_reference.md) and generated OpenAPI. The historical planning sections below include future types/routes and must not be read as implemented capability claims. Local deployment and operator commands: [deployment guide](deployment.md).

# REST contracts and implementation status

Phase 6 adds validated profile/preference writes, owned alert CRUD/history/evaluation, public bounded city-refresh jobs/status and protected queue/audit reads. Units and the conservative AQI profile are derived server-side for alerts; only in-app station/modelled alerts are accepted. Generated OpenAPI/TypeScript is authoritative for this implemented subset; see [integration contracts](integration.md).

Phase 4 adds trained-model prediction, metrics/reports/backtest/SHAP/monitoring endpoints and protected training/promotion actions; see [ML contracts and operation](ml_pipeline.md). ML uses explicit experimental opt-in and never silently replaces external forecasts.

Phase 3 additions are documented in [environment integration](environment_integration.md): verified geocoding, source health, external forecasts, weather history, map-ready geography and admin ingestion jobs/logs. Generated OpenAPI is authoritative for implemented schemas. Public current/history reads remain stored-data queries; they never silently fetch or replace their selected data kind.

Base path `/api/v1`; JSON UTF-8. Phase 2 implements health/readiness, locations, stations, current/history, models, owned alerts, register/login/refresh/logout and current profile. Other endpoints remain planned except the Phase 3 additions described above. See [backend setup](backend_setup.md) for exact implemented behavior; running `/openapi.json` is the executable contract. `public`, `member`, `admin` denote minimum authorization; ownership applies to all member resources. UUID identifiers are validated. Datetimes use ISO 8601 with an explicit offset and UTC responses. No NaN/Infinity. Unknown request fields are rejected.

Phase 2 scope refinements: stations require `location_id` (bbox is deferred), history supports `interval=hour` and retained measurement periods only, metadata horizon filters support 1..72 hours, and AQI remains null with an explicit not-implemented warning. Current caps each domain at 200 series with a truncation warning. Model listings expose stored training lineage without artifact paths or invented evaluation scores. Full-product common types below describe eventual capabilities; the generated Phase 2 schemas describe currently returned fields.

## Common types

- `Location`: id, name, country_code, region nullable, latitude, longitude, timezone.
- `Provenance`: source_id, source_name, source_url, attribution, license_url nullable, kind (`station_observation|modelled_estimate|external_forecast|ml_prediction`), station_id nullable, spatial_support (`station|grid`), coordinates, grid_resolution_km nullable, issued_at nullable, retrieved_at, model_version nullable.
- `Measurement`: variable, value(number|null), unit, period_start, period_end, quality_flags(string[]), provenance, status (`available|stale|missing|rejected`), reason nullable.
- `AQI`: value(integer|null), standard_code, standard_version, category nullable, dominant_pollutant nullable, window_start, window_end, sub_indices(array of pollutant/value/valid_hours), status (`available|insufficient_data|out_of_range`), reason nullable, kind, input_ids. It is a derived index; provenance of inputs remains available.
- `ForecastPoint`: valid_at, horizon_hours, variable, value nullable, unit, lower_bound nullable, upper_bound nullable, interval_method nullable, interval_level nullable, quality_flags.
- `ForecastRun`: id, location_id, kind, issued_at, available_at, feature_cutoff_at, provenance, points(ForecastPoint[]), aqi(AQI[]), status, reason nullable. A response never merges two origins into one run.
- `Metric`: model_version, target, horizon_hours, location_id nullable, split, name, value nullable, undefined_reason nullable, unit, n_samples, dataset_version, evaluation_period.
- `Job`: id, kind, status, created_at, started_at nullable, finished_at nullable, error_code nullable.

Success envelope: `{data: object|array|null, meta: {request_id, generated_at, status, next_cursor?, warnings: string[]}}`. Lists use opaque cursor pagination (`limit` default 50, 1..200, `cursor` optional) sorted by time then ID. `next_cursor=null` ends pagination. Stable filter and sort binding prevents cursor reuse across unrelated queries.

Error envelope: `{error: {code, message, details: [{field, message}]}, request_id}`. Statuses: 400 malformed cursor/unsupported combination; 401 missing/expired auth; 403 forbidden; 404 resource absent; 409 conflict; 422 validation; 429 rate limited with Retry-After; 503 infrastructure/provider unavailable when no usable stored result exists. A valid empty history returns 200 with `data: []`. Insufficient model training returns 200 with `data: null`, `meta.status=unavailable`, warning `INSUFFICIENT_TRAINING_DATA`; it must not trigger an automatic external forecast substitution. Existing stale values may return 200 status stale with exact timestamps. Secrets, SQL and stack traces never enter errors.

## Query conventions

`location_id` is required for time-series endpoints. Optional `station_id` must belong to that location; selection never implies a fabricated station. `start/end` form `[start,end)`; start < end, max 366 days for history/analytics and 31 days per synchronous CSV. `pollutant` ∈ pm25,pm10,no2,so2,co,o3,nh3,pb when supported. `source_kind` is mandatory for comparisons and defaults to station_observation for current/history. `standard` defaults to CPCB_NAQI for India; unsupported standards return 422. `horizon_hours` ∈ 1,6,12,24,48,72. Provider/model availability may limit supported horizons; reject unsupported requests explicitly. Forecasts are hourly sequences through the requested horizon, not just one endpoint value.

Canonical units: pollutant µg/m³ except CO mg/m³; temperature °C, humidity %, wind m/s. Conversion occurs server-side with traceable original units. Daily windows use the location's IANA timezone with UTC boundaries in the response. Daily summaries never imply a daily AQI from averaging hourly index values.

## Endpoint inventory

All successful reads are 200 unless specified. POST creations return 201 and Location; PATCH returns updated resource 200; DELETE returns 204 without envelope. Auth endpoints use no-store caching. Public scientific responses may cache only by full query/source/auth context and report freshness.

| Method and path | Auth | Request | Response |
|---|---|---|---|
| GET `/health` | public | none | `{status: alive}`; process liveness only |
| GET `/health/ready` | public | none | `{status: ready, database: reachable}` or 503; no credentials |
| POST `/auth/register` | public | email, password (12..128 chars) | minimal user; duplicate 409; never auto-admin |
| POST `/auth/login` | public | email, password | access_token, token_type=Bearer, expires_in; refresh cookie |
| POST `/auth/refresh` | session | refresh cookie and CSRF defense | rotated cookie and access token; revoked 401 |
| POST `/auth/logout` | session | refresh cookie and CSRF defense | 204, revoke session and clear cookie |
| GET `/users/me` | member | none | id, email, role, active, email_verified |
| PATCH `/users/me` | member | display_name optional | profile; email/password change require later dedicated reauthentication contracts |
| GET/PATCH `/users/me/preferences` | member | PATCH theme, timezone, default_location_id, standard | preferences |
| GET `/users/me/locations` | member | list controls | saved Location[] |
| POST `/users/me/locations` | member | location_id, label optional | saved location; duplicate 409 |
| DELETE `/users/me/locations/{location_id}` | member | owned identifier | 204 |
| POST `/users/me/email-verification` | member | none | 202 generic accepted; rate-limited send to own address |
| POST `/auth/verify-email` | public | single-use token | verification result; invalid/expired 422 |
| GET/POST `/users/me/notification-consents` | member | POST channel=email, granted(boolean), policy_version | consent history or current consent record; revocation immediate |
| GET `/air-quality/locations` | public | q(2..100 chars), country=IN, cursor, limit | Location[]; geocoder/source attribution |
| POST `/locations/resolve` | public | latitude, longitude | Location; explicitly chosen coordinates, no station creation |
| GET `/air-quality/stations` | public | location_id or bbox, source_id optional, list controls | verified stations with coordinates/operator/source |
| GET `/air-quality/current` | public | location_id, station_id?, source_kind?, standard? | location, measurements[], weather[], aqi nullable, freshness |
| GET `/air-quality/history` | public | location_id, start,end,pollutant,source_kind,station_id?, interval=hour/day, list controls | timestamped Measurement[] with aggregation and coverage |
| GET `/air-quality/history/export` | public | same filters; format=csv | text/csv attachment; time, value, unit, source, kind, station, quality; escape formula-leading text |
| GET `/forecast/hourly` | public | location_id,horizon_hours,kind=external_forecast or ml_prediction,pollutant, model_version? | ForecastRun; no silent origin fallback |
| GET `/forecast/daily` | public | same plus timezone optional matching location | run, daily mean/min/max concentrations and coverage; eligible derived AQI separately |
| GET `/forecast/model` | public | location_id,horizon_hours,pollutant, model_version? | ML ForecastRun or explicit unavailable |
| GET `/analytics/trends` | public | location_id,start,end,pollutant,source_kind,interval=day/week/month | series, coverage, extrema, seasonal grouping |
| GET `/analytics/correlations` | public | location_id,start,end,pollutant,weather_variable | coefficient nullable,method=pearson,n_pairs,alignment,coverage,limitations |
| GET `/models` | public | target?,horizon_hours?, list controls | model versions, training periods, scope, status and dataset lineage |
| GET `/models/metrics` | public | model_version?,target,horizon_hours,split=test | Metric[]; only comparable datasets grouped together |
| GET `/models/{version}/predictions` | public | split=test,start?,end?,list controls | actual/predicted pairs from held-out experiment |
| GET `/models/{version}/explanations` | public | forecast_record_id | SHAP base/contributions and limitations or unavailable |
| GET `/insights` | public | location_id,kind,start?,end?,list controls | evidence-backed insights, reference IDs, limitations |
| GET `/health-advisories` | public | location_id,standard,kind | category guidance, source, disclaimer; unavailable when no eligible category |
| GET `/sources` | public | none | attribution, coverage, semantic type, latest ingestion status without private errors |
| GET `/alerts` | member | list controls | owned AlertRule[] |
| POST `/alerts` | member | AlertRuleCreate | created rule; email requires verified address and active consent |
| PATCH `/alerts/{alert_id}` | member | editable AlertRuleCreate fields | owned updated rule |
| DELETE `/alerts/{alert_id}` | member | owned identifier | 204 |
| GET `/alerts/history` | member | start?,end?,list controls | own events and delivery status |
| GET `/admin/ingestion-status` | admin | source_id?,list controls | ingestion run counts, failures, timestamps |
| GET `/admin/system-status` | admin | none | API/database/queue health, job lag, last ingestion |
| GET `/admin/users` | admin | list controls | paginated users, no hashes |
| PATCH `/admin/users/{user_id}` | admin | role?,active? | user; block self-removal of last active admin |
| GET `/admin/training-runs` | admin | list controls | training runs and status |
| POST `/admin/ingestion-jobs` | admin | source_id,location_id?,start?,end?; Idempotency-Key header | 202 Job, duplicate returns same job |
| POST `/admin/training-jobs` | admin | dataset_version,algorithm,target,horizon_hours,configuration; Idempotency-Key | 202 Job; validated approved inputs only |
| GET `/admin/jobs/{job_id}` | admin | identifier | Job |
| PATCH `/admin/models/{version}` | admin | status=active or retired | model version; promotion requires validation gates; audited |
| GET `/admin/audit` | admin | start?,end?,list controls | redacted audit records |

`AlertRuleCreate`: location_id, metric (`aqi` or supported pollutant), threshold(nonnegative finite number; AQI 0..500), unit (canonical), standard_code/version required for AQI, data_kind, channel(in_app/email), cooldown_minutes (15..10080), enabled(default true). AQI is unitless `index`. Evaluation is threshold crossing with cooldown, not a notification for every sample. Distinct source/run/window evidence contributes to a stable deduplication key; database uniqueness plus outbox delivery suppresses duplicates. Email retries use provider idempotency when supported; exactly-once external delivery cannot be guaranteed.

## Contract verification plan

Generate OpenAPI from Pydantic in Phase 2, check request/response nullability, error envelopes and pagination. PostgreSQL integration tests verify ownership, revision deduplication, migration constraints and valid unavailable responses. Later tests cover provider failures, invalid location/horizon, insufficient training data and model-load failure. No fabricated numeric response examples or tests have been seeded in Phase 1.
