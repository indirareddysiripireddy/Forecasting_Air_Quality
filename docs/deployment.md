> Live update, 11 December 2026: accounts, saved preferences and in-app alerts now use the hosted FastAPI service and dedicated Neon PostgreSQL database in the existing Vercel account. Prior browser-only/unhosted statements below are historical for those features. [Current deployment and limitations](live_backend.md).

> Newer Vercel/Stitch deployment: [public site, location flow and backend connection guide](stitch_update.md). Its runtime API gateway supersedes the build-time rewrite description below. The following Phase 8 Docker/native baseline remains useful; Docker execution is still unverified.

# Local deployment and demonstration

This is a local academic demonstration, not an internet-facing production deployment. Credentials, retained observations and model artifacts are private local state. Never replace an existing `.env` or delete volumes to get a clean demo.

## Verification boundary

The Windows native stack is executable on this workspace. Dockerfiles and Compose are supplied and checked with the official Compose CLI. **Docker Engine/Desktop is absent here: no image build or container startup has been verified.** Installing a CLI alone does not supply an engine. The [completion report](project_completion_report.md) and [Phase 8 evidence](verification/phase8_summary.json) distinguish these checks.

## Prerequisites

Native: Python 3.12, Node.js 24 with npm, PostgreSQL 16, internet for package installation and real provider retrieval. Browser automation additionally requires Edge. Containers: Docker Engine with Compose supporting healthy/completed dependency conditions, Linux containers and sufficient disk/RAM for the Python ML libraries. Start the engine before running Compose. Use a current supported runtime from [Docker's installation documentation](https://docs.docker.com/get-started/get-docker/).

The dependency locks preserve exact tested library versions. Base image tags track Python 3.12/Node 24/PostgreSQL 16 on Debian Bookworm; image digests are not claimed pinned or audited. Linux wheel availability and native-library compatibility remain unverified until the image builds actually run.

## Docker configuration and startup

From the repository root:

```powershell
python infrastructure/scripts/configure.py docker
docker info
docker compose version
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up --build -d --wait --wait-timeout 180
docker compose --env-file .env.docker ps -a
```

The generator creates ignored `.env.docker` with independent random database/JWT/artifact secrets. It refuses to overwrite any existing configuration. The template is [infrastructure/docker/.env.example](../infrastructure/docker/.env.example). Keep the generated values stable: PostgreSQL initialization variables do not reset an existing volume's password, and artifact signatures depend on the signing key. Generated passwords are URL-safe; if editing manually, use URL-safe values because the database URL is constructed from them. Restrict Windows file ACLs; POSIX creation mode is 0600. Do not publish resolved `compose config` output because it includes secrets; use `--quiet` for checks.

If native servers already occupy 3000/8000, set `WEB_PORT=3100` and `API_PORT=8100` privately in `.env.docker`, or stop those foreground servers first. Access `http://localhost:<WEB_PORT>` and `http://127.0.0.1:<API_PORT>/docs`. Keep using the same browser origin for refresh cookies.

Compose provides seven services:

| Service | Purpose and startup dependency |
|---|---|
| `db` | PostgreSQL 16, SCRAM host authentication, UTC sessions, persistent named volume; no published host port |
| `migrate` | One-shot Alembic upgrade to head after database health; API/workers wait for exit code 0 |
| `api` | Non-root FastAPI, loopback host port, readiness healthcheck, read-only dataset/model mounts |
| `frontend` | Non-root optimized standalone Next.js, internal `http://api:8000` rewrite, loopback host port; waits for API readiness |
| `ingestion-worker` | Durable environmental ingestion jobs; external requests happen server-side |
| `ml-worker` | Explicit queued ML training jobs and writable dataset/model volumes |
| `alert-worker` | Owned evidence-based in-app evaluation; no external email/push |

PostgreSQL health and successful migration ordering follow [Docker's dependency semantics](https://docs.docker.com/compose/how-tos/startup-order/). Worker containers do not have misleading HTTP healthchecks; running status alone does not prove a job succeeded. Inspect job/ingestion/training outcomes in the admin UI/API. The frontend image uses Next.js standalone output and explicitly copies static/public assets. Its API origin is baked at build time: changing an environment value after the build does not retarget rewrites; rebuild instead.

The backend is intentionally `APP_ENV=development`: this isolated local network uses HTTP and no database TLS. `NODE_ENV=production` describes the optimized frontend build only. HTTPS, separate least-privilege migration/runtime roles, verified database TLS, trusted ingress/distributed limiting, backups and load testing remain prerequisites for public hosting. This Compose file does not claim to implement them.

## Fresh Docker database: obtain real data

The first boot creates schema only, no cities, fake observations, accounts or trained models. In the UI, search and select a real Indian city under Location explorer, then retrieve estimates. The ingestion worker processes genuine provider jobs. An unavailable provider produces an explicit error, never a sample substitute.

Operator equivalent (commands require the running Compose stack):

```powershell
docker compose --env-file .env.docker exec api python -m app.data_ingestion.cli --search "New Delhi" --country IN
docker compose --env-file .env.docker exec api python -m app.data_ingestion.cli --resolve-id 1261481
```

Use the returned UUID, not a UUID from another database. `1261481` was verified for New Delhi; search/resolve still verifies upstream metadata. Replace `<location-uuid>` below:

```powershell
docker compose --env-file .env.docker exec api python -m app.data_ingestion.cli --location-id <location-uuid> --provider open_meteo_air_quality --past-days 10 --forecast-hours 72
docker compose --env-file .env.docker exec api python -m app.data_ingestion.cli --location-id <location-uuid> --provider open_meteo_weather --past-days 10 --forecast-hours 72
```

## Native setup

Create the root virtual environment and install the exact lock (POSIX uses `.venv/bin/python` in place of the Windows executable):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
python infrastructure/scripts/configure.py native
```

Existing `.env` is preserved. On a new PostgreSQL installation, open `psql -U postgres`, create a local account/database and set its password interactively:

```sql
CREATE USER aerosense;
\password aerosense
CREATE DATABASE aerosense OWNER aerosense;
```

Privately set `DATABASE_URL=postgresql+psycopg://<user>:<URL-encoded-password>@127.0.0.1:<port>/<database>` in `.env`. Never paste real credentials into documentation or Git. Start PostgreSQL using its installer/service or your own cluster manager. This workspace already has its verified private cluster on port 55433; do not initialize it again.

```powershell
python infrastructure/scripts/local.py migrate
python infrastructure/scripts/local.py api
```

Use separate foreground terminals for each long-running process:

```powershell
python infrastructure/scripts/local.py ingestion
python infrastructure/scripts/local.py ml-worker
python infrastructure/scripts/local.py alerts
```

Build the native frontend from `frontend/`:

```powershell
cd frontend
npm ci
npm run build
cd ..
python infrastructure/scripts/local.py frontend
```

This regular build uses `next start`. For development, stop the preview and use `npm run dev` from `frontend/`. To verify the same standalone packaging strategy as the Docker image, build with `NEXT_STANDALONE=1` and then use `python infrastructure/scripts/local.py standalone`. That command copies required public/static assets into `.next/standalone` and starts its generated `server.js` on loopback:3000. POSIX: `NEXT_STANDALONE=1 npm run build`; PowerShell: `$env:NEXT_STANDALONE='1'` before building. Do not use `next start` for a standalone build. Native `BACKEND_API_URL` defaults to `http://127.0.0.1:8000`; Docker builds use `http://api:8000`.

For operator ingestion/ML commands, set `$env:PYTHONPATH='backend'`, then use the root venv's Python with the same `-m app...` module commands shown above without `docker compose ... exec api`. Source keys stay server-only. The frontend needs no database, JWT or provider secrets.

## Administrator demo access

Register an account through the real UI first. No default administrator password or role-grant API exists. A trusted operator with private database access can explicitly promote an existing active local account:

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.ops.cli --email your-registered-address@example.com
# Docker equivalent:
docker compose --env-file .env.docker exec api python -m app.ops.cli --email your-registered-address@example.com
```

Reload/sign in again to refresh the visible role. The command records an audit UUID, is idempotent, and refuses `APP_ENV=production`, nonexistent and inactive users. It does not create an account or print/set a password. This command was tested on isolated fixtures, not used to grant access to an unknown real account.

## Model collection, training and persistence

No model is bundled into an image. A new database reports no trained model honestly. Keep PostgreSQL metadata, immutable dataset/model files and the corresponding signing key together. See [ML methodology and commands](ml_pipeline.md).

For a new **modelled-target research** experiment, use the writable `ml-worker` service for these operator commands:

```powershell
docker compose --env-file .env.docker exec ml-worker python -m app.ml.cli collect --location-id <location-uuid> --days 92
docker compose --env-file .env.docker exec ml-worker python -m app.ml.cli export --location-id <location-uuid> --kind modelled_estimate --air-source open_meteo_air_quality --weather-source open_meteo_weather
docker compose --env-file .env.docker exec ml-worker python -m app.ml.cli train --dataset-id <returned-dataset-uuid> --target pm25 --horizon 24 --mode retrospective_research
docker compose --env-file .env.docker exec ml-worker python -m app.ml.cli predict --location-id <location-uuid> --target pm25 --horizon 24 --experimental
```

This actually trains LR/RF/XGBoost only if the real retained dataset meets eligibility requirements. Do not shorten holdouts or fabricate data to get a green demo. Collection depends on network access/provider coverage and may take multiple requests. Strict mode is the default for training; research mode is an explicit opt-in because historical publication availability is unverified. These models remain unpromoted. Operational station models need configured observed history and strict validation.

Refresh recent real inputs before live inference; stale/missing lags produce an unavailable status. Inference can run through `/api/v1/forecast/model?...&experimental=true`, the UI research tab, or the CLI. Compare only actual matching-cohort metrics. `report --output /tmp/aerosense-report` exports evaluation reports inside the container; copy them out before replacing it.

Existing Windows artifact/database absolute paths and signatures are **not automatically portable** to a fresh Linux volume or different signing key. Do not copy `ml/` alone and claim the models were restored. Retrain against a new snapshot on the target environment, or implement/verify a deliberate metadata/path/signature migration. The current native demo can use its 57 verified existing research models without changing credentials.

## Stop, update and preserve data

```powershell
docker compose --env-file .env.docker logs --tail 100 api ingestion-worker ml-worker
docker compose --env-file .env.docker stop
# Remove containers/network while retaining named data volumes:
docker compose --env-file .env.docker down
# After code/dependency changes:
docker compose --env-file .env.docker build
docker compose --env-file .env.docker run --rm migrate
docker compose --env-file .env.docker up -d --wait
```

Do not use `down -v` against useful data. Back up PostgreSQL with a logical `pg_dump` and back up both artifact volumes plus private signing configuration. Avoid binary output redirection through older PowerShell: write the dump to a file inside the database container and use `docker compose cp`. Cross-version restores, volume ownership, interruption/restart behavior and artifact restore must be rehearsed before relying on a backup; container backup/restore has not been verified on this machine.

## Troubleshooting

- No Docker engine: `config --quiet` can pass without any containers. `docker info` must succeed before builds/startup can be verified.
- Port conflict: select alternate host ports or stop the existing local server. Do not kill unrelated user processes.
- API/worker cannot start: inspect `migrate` logs/exit code, DB health and private environment. Do not bypass migration ordering or seed replacement readings.
- Fresh blank dashboard: resolve a real city and request ingestion; schema creation does not imply data collection.
- No ML prediction: inspect model availability, exact trained lead/source/grid, recent causal lag history, signature and library compatibility. A research model does not establish operational accuracy.
- AQI/alerts waiting: see [conservative AQI behavior](aqi.md). Concentrations alone do not establish verified Indian AQI.
- Provider outage: retain its sanitized failure/source status and retry within actual provider quotas. OpenAQ/CPCB require configured authorized access; they are not silently replaced with grid data.

Follow the [demo script](demo.md), [implemented API reference](api_reference.md) and [testing guide](testing.md) for actual acceptance checks.
