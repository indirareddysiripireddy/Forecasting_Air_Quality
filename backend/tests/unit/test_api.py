import json
import logging
import uuid

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.logging import JSONFormatter
from app.main import RateLimiter
from app.schemas import HistoryQuery, LocationCreate
from app.services.pagination import CursorPager


def test_health_and_openapi(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "alive"
    assert response.json()["meta"]["request_id"] == response.headers["x-request-id"]
    schema = client.get("/openapi.json").json()
    for path in (
        "health",
        "air-quality/current",
        "air-quality/history",
        "air-quality/locations",
        "air-quality/stations",
        "models",
        "alerts",
    ):
        assert "/api/v1/" + path in schema["paths"]
    assert "security" in schema["paths"]["/api/v1/alerts"]["get"]


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/air-quality/current",
        "/api/v1/air-quality/current?location_id=invalid",
        "/api/v1/air-quality/locations?limit=201",
        "/api/v1/air-quality/locations?extra=value",
        "/api/v1/air-quality/stations",
        "/api/v1/models?horizon_hours=73",
        "/api/v1/air-quality/current?location_id="
        + str(uuid.uuid4())
        + "&source_kind=ml_prediction",
    ],
)
def test_validation(client, path):
    response = client.get(path)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_database_down_is_sanitized(client):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "unused" not in response.text and "psycopg" not in response.text


def test_alerts_require_auth(client):
    assert client.get("/api/v1/alerts").status_code == 401
    assert (
        client.get("/api/v1/alerts", headers={"Authorization": "Bearer malformed"}).status_code
        == 401
    )


def test_cors(client):
    good = client.options(
        "/api/v1/alerts",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert good.status_code == 200
    assert good.headers["access-control-allow-origin"] == "http://localhost:3000"
    bad = client.options(
        "/api/v1/alerts",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers
    error = client.get("/api/v1/alerts", headers={"Origin": "http://localhost:3000"})
    assert error.headers["access-control-allow-origin"] == "http://localhost:3000"
    admin_preflight = client.options(
        "/api/v1/admin/ingestion-jobs",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,idempotency-key,content-type",
        },
    )
    assert admin_preflight.status_code == 200


def test_errors_and_csrf(client):
    assert client.get("/api/v1/does-not-exist").json()["error"]["code"] == "NOT_FOUND"
    assert client.post("/api/v1/auth/refresh").status_code == 403
    response = client.post("/api/v1/auth/login", json={"email": "bad", "password": "DO_NOT_ECHO"})
    assert response.status_code == 422 and "DO_NOT_ECHO" not in response.text


def test_settings_validation(settings):
    values = settings.model_dump()
    for overrides in (
        {"database_url": "sqlite:///test"},
        {"cors_origins": "*"},
        {"jwt_signing_secret": "short"},
        {"display_timezone": "Invalid/Zone"},
        {"app_env": "production"},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **(values | overrides))


def test_time_and_coordinate_validation():
    with pytest.raises(ValidationError):
        LocationCreate(name="test fixture", country_code="IN", latitude=91, longitude=0)
    for start, end in (
        ("2026-01-01T00:00:00", "2026-01-02T00:00:00Z"),
        ("2026-01-02T00:00:00Z", "2026-01-01T00:00:00Z"),
        ("2024-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
    ):
        with pytest.raises(ValidationError):
            HistoryQuery(location_id=uuid.uuid4(), start=start, end=end, pollutant="pm25")


def test_cursor_tamper_and_scope(settings):
    from datetime import UTC, datetime
    from types import SimpleNamespace

    pager = CursorPager(settings.jwt_signing_secret.get_secret_value())
    row = SimpleNamespace(id=uuid.uuid4(), created_at=datetime.now(UTC))
    cursor = pager.encode("locations:IN", row, SimpleNamespace(key="created_at"))
    assert pager.decode(cursor, "locations:IN")[1] == row.id
    from app.core.errors import APIError

    with pytest.raises(APIError):
        pager.decode(cursor, "locations:GB")
    with pytest.raises(APIError):
        pager.decode(cursor[:-3] + "abc", "locations:IN")


def test_log_allowlist():
    record = logging.LogRecord("aerosense", logging.INFO, "", 1, "http_request", (), None)
    record.request_id = "request-id"
    record.authorization = "SECRET"
    record.password = "SECRET"
    formatted = JSONFormatter().format(record)
    assert "SECRET" not in formatted
    assert json.loads(formatted)["request_id"] == "request-id"


def test_limiter_and_429(client):
    limiter = RateLimiter()
    assert limiter.allowed("x", 1, 0)
    assert not limiter.allowed("x", 1, 1)
    assert limiter.allowed("x", 1, 61)
    client.app.state.limiter.allowed = lambda *args: False
    response = client.get("/api/v1/models")
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    assert client.get("/api/v1/health").status_code == 200


def test_unhandled_errors_are_sanitized(client):
    from app.database.session import get_session

    def failing_session():
        raise RuntimeError("secret internal stack detail")
        yield

    client.app.dependency_overrides[get_session] = failing_session
    response = client.get("/api/v1/models")
    assert response.status_code == 500
    assert "secret" not in response.text


def test_session_rolls_back(settings):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.database.session import get_session

    session = MagicMock()
    factory = MagicMock()
    factory.return_value.__enter__.return_value = session
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(session_factory=factory)))
    dependency = get_session(request)
    assert next(dependency) is session
    with pytest.raises(OperationalError):
        dependency.throw(OperationalError("statement", {}, Exception("private")))
    session.rollback.assert_called_once()


def test_admin_authorization():
    from types import SimpleNamespace

    from app.core.errors import APIError
    from app.core.security import require_admin

    with pytest.raises(APIError) as exc:
        require_admin(SimpleNamespace(role="member"))
    assert exc.value.status == 403
    admin = SimpleNamespace(role="admin")
    assert require_admin(admin) is admin


@pytest.mark.parametrize("change", ["expired", "issuer", "audience", "signature"])
def test_jwt_rejected_before_database_access(client, settings, change):
    from datetime import UTC, datetime, timedelta

    import jwt

    now = datetime.now(UTC)
    claims = {
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=1),
    }
    key = settings.jwt_signing_secret.get_secret_value()
    if change == "expired":
        claims["exp"] = now - timedelta(minutes=1)
    if change == "issuer":
        claims["iss"] = "untrusted-issuer"
    if change == "audience":
        claims["aud"] = "another-app"
    if change == "signature":
        key = "untrusted-signing-key-with-more-than-32-characters"
    token = jwt.encode(claims, key, algorithm="HS256")
    assert (
        client.get("/api/v1/alerts", headers={"Authorization": "Bearer " + token}).status_code
        == 401
    )
