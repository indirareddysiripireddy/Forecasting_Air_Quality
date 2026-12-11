# AeroSense AI

**Forecasting Air Quality: A Data Science Approach for Air Pollution Prediction**

An India-first environmental intelligence platform with a Stitch-aligned interface, real environmental/geographical data, transparent research reports and a modular FastAPI backend.

**[Open the website](https://aerosense-ai-eight.vercel.app)** · [Architecture](docs/architecture.md) · [Stitch screen mapping](docs/stitch_alignment.md) · [Development status](DEVELOPMENT_STATUS.md)

## Application

- Eleven responsive screens: landing, dashboard, location explorer, forecasts, ML comparison, historical analytics, health information, SHAP insights, alerts, preferences and operations.
- Navy/slate and light themes, emerald/cyan accents, self-hosted typography, interactive charts and OpenStreetMap geography.
- 56 verified city records plus worldwide remote search and explicit device-location consent.
- Real pollutant/weather estimates, supported recent history, external hourly/daily forecasts, source attribution, timestamps and CSV export.
- Six published New Delhi research experiments with recorded metrics, held-out predictions and SHAP reports.
- Authenticated cloud accounts, saved preferences and owned in-app alert rules/history on the public site.
- Native backend supports authenticated accounts/preferences/alerts/admin, PostgreSQL persistence, provider ingestion, job workers and signed research artifacts.

### Data integrity and deployment scope

Station observations, modelled grid estimates, third-party atmospheric forecasts and local ML research predictions remain distinct. Missing data and provider errors are never replaced with invented values. Official CPCB AQI requires eligible averaging windows/coverage; no unsupported AQI category is assigned.

The public Vercel deployment now connects to a real FastAPI API and dedicated Neon PostgreSQL database for accounts, saved profiles/preferences and owned in-app alerts. Alert evaluation runs while the Alerts page is visible or on demand; email/push and continuous closed-page monitoring are not enabled. The native ML training/inference workflows remain separate. [Live backend setup and verification](docs/live_backend.md). Research scores are retrospective evaluations against modelled targets, not station-ground-truth validation or production promotion.

## Run in VS Code on Windows

Open the repository folder. Requirements: Python 3.12, Node.js 24 or newer, and PostgreSQL 16. Keep existing configuration/data if you are using the original workspace.

For a **new checkout**:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
python infrastructure/scripts/configure.py native
```

Start PostgreSQL, create a dedicated application database/user, and privately set `DATABASE_URL` in the generated root `.env`. The configuration helper generates application secrets and refuses to overwrite an existing `.env`. Keep signing secrets stable when retaining trained artifacts. Never commit private environment files.

Run migrations and the API from the project root:

```powershell
.\.venv\Scripts\python.exe infrastructure/scripts/local.py migrate
.\.venv\Scripts\python.exe infrastructure/scripts/local.py api
```

In another VS Code terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [localhost:3000](http://localhost:3000). Swagger: [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Stop an existing server before starting another on the same port. Do not build and run the development server against the same `.next` directory simultaneously.

Optional background services, each in a separate terminal at the repository root:

```powershell
.\.venv\Scripts\python.exe infrastructure/scripts/local.py ingestion
.\.venv\Scripts\python.exe infrastructure/scripts/local.py ml-worker
.\.venv\Scripts\python.exe infrastructure/scripts/local.py alerts
```

These are foreground processes; stop with Ctrl+C. A fresh database contains schema, not invented observations or bundled private models. Resolve a real city and retrieve provider data before expecting environmental records. See [data ingestion](docs/data_sources.md) and [training methodology](docs/methodology.md).

For a production frontend build, stop the frontend, run `npm.cmd run build` inside `frontend`, then run `python infrastructure/scripts/local.py frontend` from the root. Server-only `BACKEND_API_URL` defaults to `http://127.0.0.1:8000` locally; set a trusted reachable HTTPS origin when connecting the public deployment to the full backend.

## Docker

```powershell
python infrastructure/scripts/configure.py docker
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up --build -d --wait --wait-timeout 180
```

The seven-service configuration includes PostgreSQL, migrations, API, frontend and workers. Private Docker configuration is separate from native configuration. Compose configuration was validated; container execution remains unverified on the original machine because no Docker engine was installed. Do not remove useful database/model volumes. [Deployment guide](docs/deployment.md).

## Checks

```powershell
cd frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

Backend tests require the isolated PostgreSQL test setup described in [testing documentation](docs/testing.md); never point destructive test setup at your normal database.

Latest UI verification: **41 unit/API tests passed**, **eight real-provider browser workflows passed**, production build and strict TypeScript passed. Eleven-page responsive/accessibility evidence is in [the Stitch verification report](docs/verification/stitch-alignment/report.json). Historical backend verification recorded **154 passed**; this UI update does not imply a new backend test run. [Browser workflow evidence](docs/verification/stitch_alignment_workflows.json).

## Repository structure

```text
frontend/                 Next.js, typed APIs, shared UI, charts/maps and tests
backend/                  FastAPI, domain models, repositories, providers and workers
ml/                       Pipeline structure; private datasets/artifacts are ignored
infrastructure/           Safe configuration helpers and local startup commands
docs/                     Architecture, methodology, data sources and actual verification
compose.yaml              Local deployment services and persistent named volumes
.env.example              Configuration template without real credentials
DEVELOPMENT_STATUS.md     Current capabilities, limitations and recorded checks
```

Further reading: [Data sources](docs/data_sources.md), [ML methodology](docs/methodology.md), [AQI methodology](docs/aqi.md), [Public section boundaries](docs/public_sections.md), [Project completion report](docs/project_completion_report.md).
