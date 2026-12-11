import logging
import threading
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.environment import router as environment_router
from app.api.v1.integration import router as integration_router
from app.api.v1.routes import router
from app.core.config import Settings
from app.core.errors import error_response, install_handlers
from app.core.logging import configure_logging
from app.core.request_limits import RequestBodyLimit
from app.database.session import build_engine, session_factory
from app.services.providers.http import DatabaseHttpStore, ProviderHTTP


class RateLimiter:
    """Bounded per-process fixed-window limiter; distributed enforcement belongs at ingress."""

    def __init__(self):
        self.buckets = OrderedDict()
        self.lock = threading.Lock()

    def allowed(self, key, maximum, now):
        with self.lock:
            count, deadline = self.buckets.pop(key, (0, now + 60))
            if now >= deadline:
                count, deadline = 0, now + 60
            self.buckets[key] = (count + 1, deadline)
            while len(self.buckets) > 10000:
                self.buckets.popitem(last=False)
            return count < maximum


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    sessions = session_factory(engine)
    provider_http = ProviderHTTP(settings, DatabaseHttpStore(sessions))

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            provider_http.close()
            engine.dispose()

    app = FastAPI(
        title="AeroSense AI API",
        version="0.6.0",
        lifespan=lifespan,
        description="Environmental intelligence, research ML, owned alerts and authenticated application integration. Source kinds and scientific eligibility remain explicit.",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = sessions
    app.state.provider_http = provider_http
    app.state.limiter = RateLimiter()
    app.state.auth_gate = threading.BoundedSemaphore(settings.auth_concurrency)
    install_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.include_router(environment_router, prefix="/api/v1")
    if settings.enable_ml_routes:
        from app.api.v1.ml import router as ml_router

        app.include_router(ml_router, prefix="/api/v1")
    app.include_router(integration_router, prefix="/api/v1")

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        # Generate trusted IDs; don't echo attacker-controlled log content.
        request.state.request_id = str(uuid.uuid4())
        started = time.monotonic()
        peer = request.client.host if request.client else "unknown"
        auth_path = request.url.path.startswith("/api/v1/auth/")
        key = (peer, "auth" if auth_path else "read")
        exempt = request.url.path in {"/api/v1/health", "/api/v1/health/ready"}
        if not exempt and not app.state.limiter.allowed(key, 20 if auth_path else 120, started):
            response = error_response(
                request, 429, "RATE_LIMITED", "Too many requests", headers={"Retry-After": "60"}
            )
        else:
            admitted = not auth_path or app.state.auth_gate.acquire(blocking=False)
            if not admitted:
                response = error_response(
                    request,
                    503,
                    "AUTH_BUSY",
                    "Authentication is busy; please retry",
                    headers={"Retry-After": "1"},
                )
            else:
                try:
                    response = await call_next(request)
                except Exception as exc:
                    logging.getLogger("aerosense").error(
                        "request_failure",
                        extra={
                            "request_id": request.state.request_id,
                            "error_type": type(exc).__name__,
                        },
                    )
                    response = error_response(
                        request, 500, "INTERNAL_ERROR", "An internal error occurred"
                    )
                finally:
                    if auth_path:
                        app.state.auth_gate.release()
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if auth_path or request.url.path.startswith(
            ("/api/v1/alerts", "/api/v1/users/", "/api/v1/admin/")
        ):
            response.headers["Cache-Control"] = "no-store"
        route = request.scope.get("route")
        logging.getLogger("aerosense").info(
            "http_request",
            extra={
                "request_id": request.state.request_id,
                "method": request.method,
                "path": getattr(route, "path", "unmatched"),
                "status_code": response.status_code,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            },
        )
        return response

    app.add_middleware(RequestBodyLimit, maximum=settings.max_request_bytes)
    # Outermost CORS also covers size, auth-capacity and rate-limit failures.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Protection", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    return app
