# Development status

Updated: 2026-12-10 (Asia/Kolkata). **Phase 8 local deployment preparation is delivered; native demonstration is verified. Container execution remains blocked/unverified because Docker Engine/Desktop is absent.** No public deployment or full official AQI/operational-model completion is claimed.

## Delivered deployment files

- `frontend/Dockerfile`: multi-stage Next.js standalone image, public/static assets, non-root runtime and healthcheck.
- `backend/Dockerfile`: locked Python 3.12 environment, native runtime libraries, non-root API/worker image and readiness check.
- `compose.yaml`: private PostgreSQL, one-shot migration dependency, API/frontend and ingestion/ML/alert workers; named database/dataset/model volumes and loopback host ports.
- `.dockerignore`, root `.env.example`, `infrastructure/docker/.env.example`: private/build exclusions and separate native/Docker configuration.
- `infrastructure/scripts/configure.py`: generates independent random secrets once and refuses to replace existing configuration.
- `infrastructure/scripts/local.py`: foreground migrate/API/frontend/standalone/worker commands; standalone asset packaging was exercised.
- `backend/app/ops/cli.py`: audited, idempotent local administrator grant for an existing active account; refuses production and missing/inactive accounts. No public role-grant API or default password.
- Deployment, demo, exact implemented API, AQI and final completion documentation; architecture/data-source/methodology/testing updates.

## Actual Phase 8 results

| Check | Result |
|---|---|
| Complete PostgreSQL-backed pytest suite | **153 passed**, 0 failed/skipped, 103.37 seconds |
| API operation execution | **45/45** operations exercised successfully, plus validation/auth/error cases |
| Frontend unit/API tests | **28 passed** |
| Standalone production browser regression | **15 passed**, 0 failed/skipped, 138.00 seconds |
| Genuine-data application workflows | **9 passed**, 0 failed/skipped, 133.21 seconds |
| Automated accessibility/responsive | 11 pages in both themes; actual populated forecast/model/history checks; phone/tablet/desktop overflow checks passed |
| Fresh native PostgreSQL | Initialized/started; all migrations to 0007, metadata consistency and 35 application tables verified; temporary cluster stopped |
| Fresh real data integration | New Delhi geocoding plus Open-Meteo AQ/weather ingestion succeeded; API returned genuine measurements with null AQI |
| Trained native model inference | Existing signed research model produced a real prediction after successful real input refresh |
| Frontend/backend startup/communication | Standalone server/proxy HTTP 200; normal API startup helper and migration helper worked; served/generated OpenAPI match |
| Static build/checks | Standalone build, TypeScript, ESLint, Prettier, Ruff and pip consistency passed |
| Dependency advisories | Current npm audit/pip-audit reported zero known vulnerabilities |
| Compose configuration | Official checksum-verified Compose 5.8.1 parser/service/port/dependency checks passed |
| Docker image build/container startup | **Not run: no Docker engine installed** |

[Machine-readable summary](../verification/phase8_summary.json), [final completion report](../project_completion_report.md), [setup and deployment](../deployment.md), [demo instructions](../demo.md) and [testing guide](../testing.md) record scope and evidence. No fictional production data was inserted. Workflow identities stayed in the guarded test database; real development accounts were preserved. Existing 57 research models/684 actual evaluation metrics remain intact, with zero active operational models.

## Current local demonstration

The optimized standalone frontend is running at [localhost:3000](http://localhost:3000), with normal API documentation at [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). PostgreSQL, environmental ingestion, ML job and in-app alert workers use the preserved native configuration. The isolated workflow servers and fresh verification cluster were stopped. Native `.env` was not replaced; generated ignored `.env.docker` uses independent secrets/storage.

For this standalone preview, the restart command is `python infrastructure/scripts/local.py standalone`; its build uses `NEXT_STANDALONE=1`. Stop it before rebuilding or using frontend development mode. A regular build without that flag uses `local.py frontend` / `npm run start`. Do not use `next start` to launch a standalone build.

## Remaining blockers and limits

- **Containers:** install/start an engine, then actually build/start/test Compose, Linux wheels/artifact compatibility, healthchecks, volume ownership, restart and backup/restore. CLI configuration validation is not container execution evidence.
- **Scientific:** full official CPCB AQI/eligible windows, authorized station history, point-in-time publication validation and operational station accuracy remain unverified. Unsupported AQI stays null; AQI rules honestly wait. Research models stay unpromoted and negative/weak scores remain visible.
- **Features:** external email/push, verified-address/consent/recovery flows, broader role/saved-location administration and personalised AQI health advice remain unavailable.
- **Production:** HTTPS/private TLS database, least-privilege roles, trusted ingress/distributed limits, backup/restore, worker interruption/rollback, image audits and load SLOs are future release gates. Manual assistive-device and Safari/Firefox coverage are not established.

Review the completion report before describing the project as fully production-ready. No cloud service was provisioned, no external notification sent, no Git commit performed and no useful data deleted. Previous [Phase 7 status](../verification/phase7_status.md) and earlier reports are preserved.
