# Implemented API reference

Generated from the verified FastAPI OpenAPI contract. API version 0.6.0; prefix `/api/v1`. This table lists implemented operations only. Interactive documentation: `/docs`; machine-readable schema: `/openapi.json`.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/v1/admin/audit` | Administrator | Audit History |
| POST | `/api/v1/admin/ingestion-jobs` | Administrator | Enqueue |
| GET | `/api/v1/admin/ingestion-status` | Administrator | Ingestion Status |
| GET | `/api/v1/admin/jobs/{job_id}` | Administrator | Job Status |
| PATCH | `/api/v1/admin/models/{version}` | Administrator | Model Status |
| GET | `/api/v1/admin/system-status` | Administrator | System Status |
| POST | `/api/v1/admin/training-jobs` | Administrator | Training Job |
| GET | `/api/v1/admin/training-runs` | Administrator | Training Runs |
| GET | `/api/v1/air-quality/current` | Public | Current |
| GET | `/api/v1/air-quality/history` | Public | History |
| GET | `/api/v1/air-quality/locations` | Public | Locations |
| GET | `/api/v1/air-quality/stations` | Public | Stations |
| GET | `/api/v1/alerts` | Signed-in owner | Alerts |
| POST | `/api/v1/alerts` | Signed-in owner | Create Alert |
| POST | `/api/v1/alerts/evaluate` | Signed-in owner | Evaluate |
| GET | `/api/v1/alerts/history` | Signed-in owner | Alert History |
| PATCH | `/api/v1/alerts/{rule_id}` | Signed-in owner | Update Alert |
| DELETE | `/api/v1/alerts/{rule_id}` | Signed-in owner | Delete Alert |
| POST | `/api/v1/auth/login` | Public | Login |
| POST | `/api/v1/auth/logout` | Refresh cookie + CSRF header | Logout |
| POST | `/api/v1/auth/refresh` | Refresh cookie + CSRF header | Refresh |
| POST | `/api/v1/auth/register` | Public | Register |
| GET | `/api/v1/forecast/hourly` | Public | Forecast |
| GET | `/api/v1/forecast/model` | Public | Model Forecast |
| GET | `/api/v1/geography/map-config` | Public | Map Config |
| GET | `/api/v1/geography/stations.geojson` | Public | Station Geojson |
| GET | `/api/v1/health` | Public | Health |
| GET | `/api/v1/health/ready` | Public | Ready |
| POST | `/api/v1/locations/resolve` | Public | Resolve |
| GET | `/api/v1/locations/search` | Public | Search |
| POST | `/api/v1/locations/{location_id}/refresh` | Public | Refresh Location |
| GET | `/api/v1/locations/{location_id}/refresh-status` | Public | Refresh Status |
| GET | `/api/v1/models` | Public | Models |
| GET | `/api/v1/models/metrics` | Public | Model Metrics |
| GET | `/api/v1/models/{version}/explanations` | Public | Explanation |
| GET | `/api/v1/models/{version}/monitoring` | Public | Monitoring |
| GET | `/api/v1/models/{version}/predictions` | Public | Heldout |
| GET | `/api/v1/models/{version}/report` | Public | Report |
| POST | `/api/v1/predictions` | Public | Predictions |
| GET | `/api/v1/sources` | Public | Sources |
| GET | `/api/v1/users/me` | Signed-in owner | Me |
| PATCH | `/api/v1/users/me` | Signed-in owner | Update Profile |
| GET | `/api/v1/users/me/preferences` | Signed-in owner | Preferences |
| PATCH | `/api/v1/users/me/preferences` | Signed-in owner | Save Preferences |
| GET | `/api/v1/weather/history` | Public | Weather History |

## Contracts and errors

Use the generated [TypeScript/OpenAPI contracts](../frontend/src/lib/generated/openapi.json) for exact query parameters, bodies, nullability and response schemas. Success responses use `data` plus `meta` with status, request identity, generation time, pagination and warnings. Errors use `error.code`, `error.message`, sanitized details and request identity. Timestamps require explicit offsets; UTC is canonical and the UI labels display timezone.

Common failures: 400 invalid cursor/scope, 401 missing/expired credentials, 403 role/CSRF rejection, 404 unavailable identity, 409 conflict/ineligible transition, 413 oversized body, 422 validation, 429 rate limit, 503 database/provider/auth capacity outage. Missing environmental data is a typed empty/unavailable success when appropriate; it is never replaced by a fictional value.

Public POST `/predictions` is bounded research/operational concentration inference, not a training endpoint. Training and ingestion job creation are administrator-only and idempotent. Public location refresh is separately rate-limited. Current/history reads return retained data; refresh queues actual provider retrieval. AQI stays unavailable without verified compatible concentration windows. See [AQI behavior](aqi.md), [integration contracts](integration.md) and [ML operation](ml_pipeline.md).

Authentication uses memory-only access tokens and HttpOnly refresh cookies. Supply `X-CSRF-Protection: 1` for refresh/logout; cross-origin callers must match exact configured origins. Administrator roles are granted only by a trusted local operator command, never by registration or profile payloads. See [local deployment](deployment.md).
