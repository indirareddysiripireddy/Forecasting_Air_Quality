# Live accounts, preferences and in-app alerts

Updated 11 December 2026.

## Deployed resources

- Frontend: https://aerosense-ai-eight.vercel.app
- FastAPI: https://aerosense-api.vercel.app
- Dedicated Neon PostgreSQL resource: `aerosense-db`, free plan, Singapore region.
- API Vercel project: `aerosense-api`, in the same account/workspace as the existing frontend. No resource was created in the unrelated connected Render workspace.

The frontend has a server-only `BACKEND_API_URL` pointing to the API. Requests and secure refresh cookies pass through the same-origin Next.js gateway. Account/password/session/preferences/alert data is stored in the dedicated database, not browser-only fixtures. The hosted database starts with schema and verified city metadata; existing native personal accounts were not uploaded. Users create an account on the live website.

## Account and alert behaviour

Registration/sign-in uses the existing FastAPI password hashing and session implementation. Refresh cookies are Secure, HttpOnly and SameSite=Strict. Signed-in users can save profile, theme, timezone and default-city preferences, restore sessions after reload and manage their own concentration/AQI rules. All ownership checks are enforced server-side.

On the Alerts page, checks run immediately and every minute while the page is visible, plus the explicit Evaluate now action. Real compatible fresh samples and a genuine upward threshold crossing are required. Events and in-app delivery records persist in PostgreSQL and are deduplicated. No arbitrary alert is generated simply because a rule is saved. AQI rules wait when no eligible persisted AQI window exists. Email/browser-push delivery and continuous closed-page monitoring are not configured.

## Hosting profile

`python infrastructure/scripts/package_cloud_api.py` prepares the ignored `.local/cloud-api` directory from checked-in backend code. It contains the FastAPI entrypoint, pinned lightweight dependencies, Alembic migrations and city metadata. It excludes private native users, datasets and model artifacts. Scientific dependencies are loaded only by native ML routes; the cloud profile sets `ENABLE_ML_ROUTES=false`. Existing published research reports are preserved by `BACKEND_PUBLISHED_RESEARCH=1` on the frontend; these are historical reports, not live model inference.

The cloud API uses `APP_ENV=production`, a distinct generated JWT secret, exact frontend CORS origin and verified PostgreSQL TLS using the installed certificate bundle. Neon connection secrets and JWT keys are stored as private Vercel configuration. Database migrations run during the API build. Migration `0008` repairs the historical double-encoded alert-unit constraint without deleting rules or inventing observations.

`SERVERLESS_ON_DEMAND=true` performs bounded real provider ingestion for current-data requests, explicit refreshes and up to three distinct locations per alert evaluation. Recent attempts are reused for ten minutes; failures remain logged and are not replaced with fabricated values. Long-lived local workers and ML training are not represented as hosted processes. Native defaults remain unchanged.

## Operations

The API deployment folder is linked to Vercel locally. Repackage and deploy from it after backend changes. Keep private configuration/signing keys stable. The frontend is deployed separately from `frontend/`. This packaging approach uses a CLI upload; it is not an automatic Git-root deployment. Never commit `.local`, `.env` files or `.vercel` credentials.

Neon and Vercel free-plan quotas apply; no unlimited availability or paid production SLA is implied. The backend uses a small connection pool and provider cache. Additional work for larger production traffic includes distributed ingress rate limiting, operational backups/restore drills, email verification/recovery/delivery and an always-running scheduler if closed-page alerts are required.

## Actual verification

The backend regression suite passes 154 tests on PostgreSQL after applying migration 0008, including the schema that originally reproduced the invalid-unit failure. The frontend unit/API suite passes 41 tests. Live browser verification covers registration, secure cookies, session restoration, profile/preferences persistence, alert create/list/evaluate/delete, logout/login and anonymous-access denial. A separate live test produced one in-app alert from a genuine modelled ozone rise and confirmed duplicate prevention; the threshold was a verification rule, not a health recommendation. Detailed live workflow records, screenshots and account-derived verification artifacts are retained locally under the ignored `docs/verification/live_*` paths. They are intentionally excluded from the public repository.
