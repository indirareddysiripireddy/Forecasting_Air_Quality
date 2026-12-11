> Live update, 11 December 2026: accounts, saved preferences and in-app alerts now use the hosted FastAPI service and dedicated Neon PostgreSQL database in the existing Vercel account. Prior browser-only/unhosted statements below are historical for those features. [Current deployment and limitations](live_backend.md).

> Current frontend deployment and server gateway: [Stitch/Vercel architecture update](stitch_update.md#api-gateway-and-hosted-behavior). Public environmental mode is stateless; the full PostgreSQL/FastAPI/worker architecture remains the backend-connected system described below.

# Architecture specification — application and local deployment

Phase 6 connects the Next.js application through a trusted same-origin proxy and generated OpenAPI types, with durable real-provider refresh jobs, authenticated preferences, owned in-app alert evaluation/history and admin queue/audit operations. See [integration](integration.md). Phase 7 testing and hardening are complete; see [actual results and release gates](testing.md). Phase 8 supplies local Docker/Compose packaging and verified native startup; container execution is blocked by the absent Docker engine. See [deployment](deployment.md) and the [completion report](project_completion_report.md).

Phase 4 implementation: the canonical ML engine lives in `backend/app/ml/`, with immutable dataset/model artifacts under the root `ml/` directories. Training/collection execute through operator commands or durable workers; FastAPI serves versioned predictions, reports and monitoring with explicit research/operational gates. See [ML pipeline](ml_pipeline.md). Phase 5 now implements the Next.js frontend; see [frontend architecture and limitations](frontend.md).

Phase 3 implementation note: the backend now has 33 domain tables, migrations through `0004`, provider adapters, PostgreSQL-backed response cache/rate reservations, raw payload/quarantine storage, ingestion services, durable workers and an opt-in scheduler. See [environment integration](environment_integration.md), [backend setup](backend_setup.md) and [current status](../DEVELOPMENT_STATUS.md). The sections below preserve the original architecture baseline; the original diagrams remain the baseline; current implementation status is tracked separately.

## Inspection and scope

On 2026-12-10 the entire existing repository contained only `.git` metadata (hooks, refs, objects and configuration), no commits, application files, manifests, datasets or AGENTS.md inside the project. No pre-existing application technology was detected. No useful files were removed. The supplied master brief is a requirements input; the user's narrower Phase 1 instruction overrides its request to continue development.

## System boundaries

```mermaid
flowchart LR
  Browser[Next.js React TypeScript UI] --> API[FastAPI /api/v1]
  API --> Domain[Domain services: AQI, queries, authorization]
  Domain --> PG[(PostgreSQL)]
  Scheduler[Scheduler: enqueue durable jobs] --> PG
  Worker[Python worker processes] --> PG
  Worker --> Providers[OpenAQ / permitted CPCB / Open-Meteo]
  Worker --> Artifacts[Private dataset and model artifacts]
  Worker -. future .-> Email[Unimplemented email/push delivery]
  Training[Offline training pipeline] --> Artifacts
  Training --> PG
```

Start with a modular monolith and separate worker commands built from the same Python package. Avoid microservices until load justifies them. Durable PostgreSQL jobs use leases, heartbeats, attempt limits and `FOR UPDATE SKIP LOCKED`; a scheduler inserts unique scheduled jobs. Do not run ingestion or training inside HTTP requests or FastAPI in-process background tasks. Redis/cache and external queues are later options, not Phase 1 prerequisites.

The browser accesses only the API. Provider adapters run server-side, return validated normalized records and retain source payload references. Routers handle transport, services handle business rules and repositories handle SQL. Backend owns production AQI and feature transformations; `ml/` calls the same versioned functions rather than copying them. `backend/app/ml/` loads artifact manifests; `ml/training/` performs offline experiments.

## Planned repository tree

```text
aerosense-ai/
  README.md
  DEVELOPMENT_STATUS.md
  .env.example
  .gitignore
  frontend/
    public/
    src/
      app/
      components/
      features/
      hooks/
      services/
      types/
      utils/
    tests/
  backend/
    app/
      api/v1/
      core/
      database/migrations/versions/
      models/
      schemas/
      repositories/
      services/providers/
      ml/
      data_ingestion/
      forecasting/
      analytics/
      alerts/
      workers/
    tests/unit/
    tests/integration/
  ml/
    datasets/raw/
    datasets/processed/
    notebooks/
    preprocessing/
    feature_engineering/
    training/
    evaluation/
    saved_models/
  infrastructure/
    docker/
    scripts/
  docs/
    architecture.md
    database.md
    api_documentation.md
    frontend.md
    data_sources.md
    methodology.md
    model_documentation.md
    implementation_checklist.md
```

Phase 2 introduces backend manifests, migrations and `main.py`; Phase 5 introduces frontend manifests and app routes. Containers and Compose come when startup commands are verified. Empty folders are intentional architecture boundaries, not implemented services.

## Data integrity

Every measurement carries provider, source identity, source/retrieval timestamps, units, quality and spatial support. Four kinds are explicit: `station_observation`, `modelled_estimate`, `external_forecast`, `ml_prediction`. Weather reanalysis is modelled historical data. Never upgrade an estimate to an observation because its valid time is in the past.

Observed values are stored separately from forecast records. At a station, co-located series are grouped; a city is a search location, not an invented monitoring station. Nearest-station selection exposes distance; grid values expose grid coordinates and resolution when supplied. No automatic averaging across stations or providers for headline AQI. User may explicitly select a source; outages cannot silently switch the semantic data kind.

## Security and reliability plan

Public reads are rate-limited and bounded. Member endpoints enforce ownership; admin endpoints require server-side role checks and an audit event. Plan Argon2id password hashing, short-lived JWT access tokens kept in browser memory, rotating opaque refresh tokens hashed in PostgreSQL and delivered by Secure HttpOnly SameSite cookies. Validate JWT issuer, audience and expiry; revoke refresh families on reuse/logout. Same-origin reverse proxy is preferred; cross-origin cookies require explicit CORS credentials, trusted origins and CSRF defenses. Do not persist tokens in localStorage.

Provider HTTP clients have timeouts, bounded exponential backoff with jitter, Retry-After handling and a circuit breaker. Retry transient transport/429/5xx failures, not malformed data or authentication errors. Ingestion transactions normalize and deduplicate; rejected rows remain in quarantine with reason. Structured request/job IDs and redacted logs track failures without secrets. Health liveness is process-only; readiness checks the database, not third-party availability.

Initial cache is persisted normalized data plus bounded process query caching; worker cache correctness cannot depend on per-process state. Stale values remain visibly stale with original valid timestamps. No-data never becomes zero. Track ingestion age, failure rate, job lag, API latency, station coverage, model drift and delayed forecast error.

## Scaling and operations

Index location/station time-series queries, paginate and cap exports; begin with ordinary PostgreSQL tables. Add time partitioning and optional PostGIS only after measured need; neither is required for Phase 2. Store large immutable payloads, datasets and signed model artifacts outside database rows, with checksums and access controls; local directories in development, private object storage later. API and workers scale independently. Training gets resource limits and never blocks ingestion.

Plan isolated dev/test/prod databases, Alembic migrations reviewed before execution, encrypted production transport, database backups and restore drills. CI will lint/type-check, test migrations against PostgreSQL and run critical integration flows. Docker images run as non-root, with health checks and environment-driven configuration. Cloud vendor selection remains open; no external resource has been provisioned.

## Phase 8 local runtime

`compose.yaml` defines a private PostgreSQL service, a one-shot Alembic migration job, API, standalone Next.js frontend, environmental ingestion worker, ML worker and in-app alert evaluator. API/workers depend on database health and successful migrations; frontend waits for API readiness. Public host bindings are loopback only; PostgreSQL has no host binding. Durable PostgreSQL jobs coordinate work without an additional broker.

Native foreground helpers under `infrastructure/scripts/` use the existing Python/Node services. Docker uses separate `.env.docker` credentials and named PostgreSQL/dataset/model volumes, never native database files. Schema startup does not seed environmental readings or models. The trusted local administrator command is a server-side operator action with an audit UUID, not an HTTP role-grant endpoint.

The frontend Docker build enables standalone tracing, copies public/static assets and bakes only the internal API origin into rewrites. Backend/model/provider secrets never enter the browser or image build arguments. Root `.dockerignore` excludes private environments, datasets/artifacts, local clusters, dependency trees and test evidence. API mounts model/dataset volumes read-only; the ML worker writes immutable artifacts. Signed manifests and PostgreSQL metadata must be restored together; existing Windows paths/keys are not automatically portable into a fresh Linux database.

The non-root application containers use dropped capabilities, no-new-privileges, read-only root filesystems and temporary writable `/tmp`. This is local demo hardening, not verified public production infrastructure: APP_ENV stays development for local HTTP/non-TLS PostgreSQL. Container builds, Linux wheel compatibility, image CVE checks, container restart/restore and public deployment remain unverified because no engine exists on this machine. See [actual deployment evidence and limits](project_completion_report.md).
