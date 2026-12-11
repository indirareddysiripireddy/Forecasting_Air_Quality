"""Synthetic test-only records, rolled back after every test; never production seeds."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    AirQualityObservation,
    AlertRule,
    AuthSession,
    DatasetVersion,
    DataSource,
    ForecastRun,
    IngestionRun,
    Location,
    ModelVersion,
    MonitoringStation,
    Series,
    SourcePayload,
    SystemAuditLog,
    TrainingRun,
    User,
    WeatherObservation,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def location(db):
    row = Location(
        name="SYNTHETIC TEST LOCATION",
        country_code="IN",
        latitude=28.6,
        longitude=77.2,
        timezone="Asia/Kolkata",
    )
    db.add(row)
    db.flush()
    return row


@pytest.fixture
def lineage(db, location):
    now = datetime.now(UTC).replace(microsecond=0)
    source = DataSource(
        code="SYNTHETIC_TEST_ONLY",
        name="Test-only source",
        source_url="https://example.invalid",
        attribution="Synthetic fixture",
    )
    db.add(source)
    db.flush()
    station = MonitoringStation(
        source_id=source.id,
        location_id=location.id,
        external_id="test-station",
        name="SYNTHETIC TEST STATION",
        latitude=28.6,
        longitude=77.2,
    )
    run = IngestionRun(source_id=source.id, started_at=now, status="succeeded")
    db.add_all([station, run])
    db.flush()
    payload = SourcePayload(
        ingestion_run_id=run.id,
        content_hash="a" * 64,
        storage_uri="test-only://payload",
        retrieved_at=now,
    )
    series = Series(
        source_id=source.id,
        location_id=location.id,
        station_id=station.id,
        external_key="test-pm25",
        variable_code="pm25",
        canonical_unit="µg/m³",
        domain="air_quality",
        data_kind="station_observation",
        spatial_support="station",
    )
    db.add_all([payload, series])
    db.flush()
    return now, source, station, payload, series


def add_observation(db, lineage, *, offset=0, revision=1, value=12.5):
    now, _, _, payload, series = lineage
    end = now - timedelta(hours=offset)
    row = AirQualityObservation(
        series_id=series.id,
        payload_id=payload.id,
        period_start=end - timedelta(hours=1),
        period_end=end,
        retrieved_at=now,
        value=value,
        raw_unit="µg/m³",
        revision=revision,
    )
    db.add(row)
    db.flush()
    return row


def account(client, email="test-one@example.org"):
    payload = {"email": email, "password": "Synthetic-test-password-123!"}
    created = client.post("/api/v1/auth/register", json=payload)
    assert created.status_code == 201, created.text
    logged = client.post("/api/v1/auth/login", json=payload)
    assert logged.status_code == 200, logged.text
    return created.json()["data"]["id"], {
        "Authorization": "Bearer " + logged.json()["data"]["access_token"]
    }


def test_migration_schema(migrated_engine):
    tables = set(inspect(migrated_engine).get_table_names())
    assert {
        "users",
        "locations",
        "monitoring_stations",
        "air_quality_observations",
        "weather_observations",
        "forecast_records",
        "model_versions",
        "model_evaluation_metrics",
        "alert_rules",
        "user_preferences",
        "ingestion_runs",
        "system_audit_logs",
    } <= tables
    assert len(tables) == 36  # 35 domain tables plus alembic_version
    from sqlalchemy import CheckConstraint

    from app.database.base import Base

    inspector = inspect(migrated_engine)
    for name, table in Base.metadata.tables.items():
        expected = {c.name for c in table.constraints if isinstance(c, CheckConstraint)}
        actual = {c["name"] for c in inspector.get_check_constraints(name)}
        assert expected <= actual, (name, expected - actual)


def test_empty_database(pg_client, location):
    response = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(location.id)}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["measurements"] == []
    assert response.json()["data"]["aqi"] is None
    assert response.json()["meta"]["status"] == "unavailable"
    assert pg_client.get("/api/v1/models").json()["data"] == []
    missing = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(uuid.uuid4())}
    )
    assert missing.status_code == 404
    params = {
        "location_id": str(location.id),
        "pollutant": "pm25",
        "start": "2026-01-01T00:00:00Z",
        "end": "2026-01-02T00:00:00Z",
    }
    history = pg_client.get("/api/v1/air-quality/history", params=params)
    assert history.status_code == 200 and history.json()["data"] == []


def test_location_pagination_bound_to_filters(pg_client, db, location):
    for name in ["SYNTHETIC TWO", "SYNTHETIC THREE"]:
        db.add(Location(name=name, country_code="IN", latitude=0, longitude=0))
    db.flush()
    response = pg_client.get("/api/v1/air-quality/locations", params={"limit": 1})
    assert response.status_code == 200
    first = response.json()
    cursor = first["meta"]["next_cursor"]
    assert cursor
    second = pg_client.get(
        "/api/v1/air-quality/locations", params={"limit": 1, "cursor": cursor}
    ).json()
    assert first["data"][0]["id"] != second["data"][0]["id"]
    assert (
        pg_client.get(
            "/api/v1/air-quality/locations", params={"country": "GB", "cursor": cursor}
        ).status_code
        == 400
    )


def test_station_scope_and_source_filter(pg_client, db, lineage, location):
    _, source, station, _, _ = lineage
    response = pg_client.get(
        "/api/v1/air-quality/stations",
        params={"location_id": str(location.id), "source_id": str(source.id)},
    )
    assert response.status_code == 200 and response.json()["data"][0]["id"] == str(station.id)
    other = Location(name="SYNTHETIC OTHER", country_code="IN", latitude=0, longitude=0)
    db.add(other)
    db.flush()
    params = {"location_id": str(other.id), "station_id": str(station.id)}
    assert pg_client.get("/api/v1/air-quality/current", params=params).status_code == 404
    params.update(location_id=str(location.id), source_kind="modelled_estimate")
    assert pg_client.get("/api/v1/air-quality/current", params=params).status_code == 400


def test_latest_revision_missing_not_replaced(pg_client, db, lineage, location):
    add_observation(db, lineage, value=12.5)
    revised = add_observation(db, lineage, value=None, revision=2)
    params = {"location_id": str(location.id)}
    response = pg_client.get("/api/v1/air-quality/current", params=params)
    assert response.status_code == 200, response.text
    data = response.json()["data"]["measurements"]
    assert len(data) == 1 and data[0]["id"] == str(revised.id) and data[0]["value"] is None
    assert data[0]["status"] == "missing"
    assert data[0]["provenance"]["kind"] == "station_observation"
    assert data[0]["unit"] == "µg/m³"
    assert response.json()["data"]["aqi"] is None


def test_history_revision_and_half_open_range(pg_client, db, lineage, location):
    now = lineage[0]
    add_observation(db, lineage, offset=2)
    revised = add_observation(db, lineage, offset=2, revision=2, value=22.0)
    add_observation(db, lineage, offset=1)
    add_observation(db, lineage, offset=0)
    params = {
        "location_id": str(location.id),
        "pollutant": "pm25",
        "limit": 1,
        "start": (now - timedelta(hours=2)).isoformat(),
        "end": now.isoformat(),
    }
    response = pg_client.get("/api/v1/air-quality/history", params=params)
    assert response.status_code == 200, response.text
    first = response.json()
    assert first["data"][0]["id"] == str(revised.id) and first["data"][0]["value"] == 22
    assert first["meta"]["next_cursor"]
    params["cursor"] = first["meta"]["next_cursor"]
    second = pg_client.get("/api/v1/air-quality/history", params=params).json()
    assert len(second["data"]) == 1 and second["meta"]["next_cursor"] is None


def test_stale_data_and_weather(pg_client, db, lineage, location):
    now, source, station, payload, _ = lineage
    add_observation(db, lineage, offset=4)
    weather = Series(
        source_id=source.id,
        location_id=location.id,
        station_id=station.id,
        external_key="test-weather",
        domain="weather",
        variable_code="temperature",
        canonical_unit="°C",
        data_kind="station_observation",
        spatial_support="station",
    )
    db.add(weather)
    db.flush()
    db.add(
        WeatherObservation(
            series_id=weather.id,
            payload_id=payload.id,
            period_start=now - timedelta(hours=5),
            period_end=now - timedelta(hours=4),
            value=-3,
            raw_unit="°C",
            retrieved_at=now,
        )
    )
    db.flush()
    response = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(location.id)}
    )
    assert response.status_code == 200, response.text
    assert response.json()["meta"]["status"] == "stale"
    assert response.json()["data"]["weather"][0]["value"] == -3


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_pollutant_values_rejected(db, lineage, value):
    with pytest.raises(IntegrityError), db.begin_nested():
        add_observation(db, lineage, value=value)


def test_duplicate_revision_rejected(db, lineage):
    add_observation(db, lineage)
    with pytest.raises(IntegrityError), db.begin_nested():
        add_observation(db, lineage)


def test_series_domain_and_station_identity_rejected(db, lineage):
    now, source, station, payload, series = lineage
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            WeatherObservation(
                series_id=series.id,
                payload_id=payload.id,
                period_start=now - timedelta(hours=1),
                period_end=now,
                value=10,
                raw_unit="°C",
                retrieved_at=now,
            )
        )
        db.flush()
    other = Location(name="SYNTHETIC WRONG LOCATION", country_code="IN", latitude=0, longitude=0)
    db.add(other)
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            Series(
                source_id=source.id,
                location_id=other.id,
                station_id=station.id,
                external_key="wrong",
                domain="air_quality",
                variable_code="co",
                canonical_unit="mg/m³",
                data_kind="station_observation",
                spatial_support="station",
            )
        )
        db.flush()


def test_forecast_origin_cannot_masquerade(db, location):
    now = datetime.now(UTC)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            ForecastRun(
                location_id=location.id,
                kind="ml_prediction",
                issued_at=now,
                available_at=now,
                feature_cutoff_at=now,
            )
        )
        db.flush()


def test_models_are_real_metadata_only(pg_client, db, location):
    now = datetime.now(UTC)
    dataset = DatasetVersion(
        name="Synthetic test snapshot",
        manifest_uri="test-only://manifest",
        checksum="b" * 64,
        provenance={"synthetic_test_only": True},
        period_start=now - timedelta(days=100),
        period_end=now,
        row_count=100,
        feature_schema_version="test-v1",
    )
    db.add(dataset)
    db.flush()
    run = TrainingRun(
        dataset_version_id=dataset.id,
        algorithm="test-only",
        configuration={},
        random_seed=1,
        started_at=now,
        finished_at=now,
        status="succeeded",
        code_revision="test",
        environment_uri="test-only://env",
    )
    db.add(run)
    db.flush()
    model = ModelVersion(
        training_run_id=run.id,
        location_id=location.id,
        version="SYNTHETIC-TEST-MODEL",
        artifact_uri="test-only://artifact",
        checksum="c" * 64,
        target="pm25",
        horizon_hours=6,
        feature_schema_version="test-v1",
        status="registered",
    )
    db.add(model)
    db.flush()
    response = pg_client.get("/api/v1/models", params={"target": "pm25", "horizon_hours": 6})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert len(data) == 1 and data[0]["dataset_version_id"] == str(dataset.id)
    assert "artifact_uri" not in data[0] and "metrics" not in data[0]
    assert pg_client.get("/api/v1/models", params={"target": "pm10"}).json()["data"] == []


def test_auth_and_alert_ownership(pg_client, db, location):
    first_id, first_headers = account(pg_client)
    second_id, _ = account(pg_client, "test-two@example.org")
    for user_id in [first_id, second_id]:
        db.add(
            AlertRule(
                user_id=uuid.UUID(user_id),
                location_id=location.id,
                metric="pm25",
                threshold=60,
                unit="µg/m³",
                data_kind="station_observation",
                channel="in_app",
                cooldown_minutes=60,
            )
        )
    db.flush()
    response = pg_client.get("/api/v1/alerts", headers=first_headers)
    assert response.status_code == 200 and len(response.json()["data"]) == 1
    assert "user_id" not in response.json()["data"][0]
    assert db.scalar(select(User).where(User.id == uuid.UUID(first_id))).password_hash.startswith(
        "$argon2"
    )
    assert db.scalar(select(func.count()).select_from(SystemAuditLog)) == 4
    assert pg_client.get("/api/v1/users/me", headers=first_headers).json()["data"]["id"] == first_id


def test_auth_rotation_reuse_revokes_family(pg_client, db):
    _, headers = account(pg_client)
    old = pg_client.cookies.get("aerosense_refresh")
    response = pg_client.post("/api/v1/auth/refresh", headers={"X-CSRF-Protection": "1"})
    assert response.status_code == 200, response.text
    new_headers = {"Authorization": "Bearer " + response.json()["data"]["access_token"]}
    assert pg_client.cookies.get("aerosense_refresh") != old
    assert pg_client.get("/api/v1/alerts", headers=headers).status_code == 401
    pg_client.cookies.clear()
    pg_client.cookies.set("aerosense_refresh", old, path="/api/v1/auth")
    reused = pg_client.post("/api/v1/auth/refresh", headers={"X-CSRF-Protection": "1"})
    assert reused.status_code == 401 and reused.json()["error"]["code"] == "SESSION_REUSE"
    assert pg_client.get("/api/v1/alerts", headers=new_headers).status_code == 401
    assert all(s.revoked_at for s in db.scalars(select(AuthSession)))


def test_logout_and_invalid_credentials(pg_client):
    _, headers = account(pg_client)
    bad = pg_client.post(
        "/api/v1/auth/login", json={"email": "test-one@example.org", "password": "wrong"}
    )
    assert bad.status_code == 401
    assert (
        pg_client.post("/api/v1/auth/logout", headers={"X-CSRF-Protection": "1"}).status_code == 204
    )
    assert pg_client.get("/api/v1/alerts", headers=headers).status_code == 401
    assert pg_client.cookies.get("aerosense_refresh") is None


def test_duplicate_registration_and_inactive_user(pg_client, db):
    identifier, headers = account(pg_client)
    duplicate = pg_client.post(
        "/api/v1/auth/register",
        json={"email": "TEST-ONE@example.org", "password": "Synthetic-test-password-123!"},
    )
    assert duplicate.status_code == 409
    user = db.get(User, uuid.UUID(identifier))
    user.active = False
    db.flush()
    assert pg_client.get("/api/v1/alerts", headers=headers).status_code == 401


def test_readiness(pg_client):
    response = pg_client.get("/api/v1/health/ready")
    assert response.status_code == 200 and response.json()["data"]["database"] == "reachable"
