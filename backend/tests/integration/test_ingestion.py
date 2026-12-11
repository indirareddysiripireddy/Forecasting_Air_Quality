"""Synthetic fixtures are transaction-isolated; real verification is documented separately."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.data_ingestion.service import IngestionService
from app.models import (
    AirQualityObservation,
    ForecastRecord,
    ForecastRun,
    IngestionRejection,
    IngestionRun,
    Job,
    Location,
    MonitoringStation,
    SourcePayload,
    User,
    WeatherObservation,
)
from app.services.providers.http import DatabaseHttpStore, ProviderHTTP
from app.workers.ingestion import IngestionWorker
from tests.unit.test_providers import Clock, hourly_payload, make_http

pytestmark = pytest.mark.integration


@pytest.fixture
def env_location(db):
    row = Location(
        name="SYNTHETIC INGESTION CITY", country_code="IN", latitude=28.6, longitude=77.2
    )
    db.add(row)
    db.flush()
    return row


@pytest.fixture
def transport(pg_settings):
    clock = Clock()
    payload = hourly_payload(clock)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=payload)

    http = make_http(pg_settings, clock, handler)
    yield http, clock, payload, calls
    http.close()


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_store_real_semantics_and_idempotency(db, pg_settings, env_location, transport):
    http, clock, body, calls = transport
    service = IngestionService(db, pg_settings, http)
    first = service.ingest(env_location.id, "open_meteo_air_quality")
    assert first["status"] == "succeeded" and first["accepted_count"] == 24
    assert count(db, AirQualityObservation) == 12
    assert count(db, ForecastRecord) == 12
    assert count(db, MonitoringStation) == 0
    forecast = db.scalar(select(ForecastRun))
    assert forecast.kind == "external_forecast" and forecast.issued_at is None
    assert forecast.model_version_id is None and forecast.feature_cutoff_at is None
    observation = db.scalar(select(AirQualityObservation))
    assert (
        observation.observed_at and observation.latitude == 28.5 and observation.longitude == 77.1
    )
    assert observation.timestamp_semantics == "instantaneous"
    assert db.scalar(select(SourcePayload)).raw_payload["latitude"] == 28.5
    second = service.ingest(env_location.id, "open_meteo_air_quality")
    assert second["accepted_count"] == 0 and second["duplicate_count"] == 24
    assert second["details"]["cache_hit"] is True and len(calls) == 1
    assert count(db, ForecastRun) == 1 and count(db, AirQualityObservation) == 12


def test_corrections_append_revisions(db, pg_settings, env_location, transport):
    http, clock, body, calls = transport
    service = IngestionService(db, pg_settings, http)
    service.ingest(env_location.id, "open_meteo_air_quality")
    body["hourly"]["pm2_5"][0] = 88
    http.store.cache.clear()
    service.ingest(env_location.id, "open_meteo_air_quality")
    assert count(db, AirQualityObservation) == 13
    assert (
        db.scalar(select(AirQualityObservation).where(AirQualityObservation.revision == 2)).value
        == 88
    )


def test_quarantine_and_failure_logs(db, pg_settings, env_location, transport):
    http, clock, body, calls = transport
    body["hourly"]["pm10"][0] = -5
    result = IngestionService(db, pg_settings, http).ingest(
        env_location.id, "open_meteo_air_quality"
    )
    assert result["status"] == "partial" and result["rejected_count"] == 1
    rejection = db.scalar(select(IngestionRejection))
    assert rejection.reason == "INVALID_VALUE" and rejection.payload_id
    before = count(db, AirQualityObservation)
    failed = IngestionService(db, pg_settings, http).ingest(env_location.id, "openaq")
    assert failed["status"] == "failed" and failed["error_code"] == "PROVIDER_NOT_CONFIGURED"
    assert count(db, AirQualityObservation) == before
    logged = db.get(IngestionRun, uuid.UUID(failed["id"]))
    assert logged.finished_at and logged.location_id == env_location.id


def test_cache_persists_original_retrieval_and_cooldown(db, pg_settings):
    db.commit()
    sessions = sessionmaker(
        bind=db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    store = DatabaseHttpStore(sessions)
    clock = Clock()
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"synthetic_test_only": True})

    first = ProviderHTTP(
        pg_settings, store, transport=httpx.MockTransport(handler), clock=clock, sleep=clock.sleep
    )
    second = ProviderHTTP(
        pg_settings, store, transport=httpx.MockTransport(handler), clock=clock, sleep=clock.sleep
    )
    try:
        response = first.get("synthetic-test", "https://example.invalid/test")
        clock.sleep(20)
        cached = second.get("synthetic-test", "https://example.invalid/test")
        assert (
            cached.cache_hit and cached.retrieved_at == response.retrieved_at and len(requests) == 1
        )
        store.defer("synthetic-test", clock() + timedelta(seconds=120))
        with pytest.raises(Exception) as error:
            second.get("synthetic-test", "https://example.invalid/uncached")
        assert error.value.code == "PROVIDER_COOLDOWN"
    finally:
        first.close()
        second.close()


def test_environment_reads_never_convert_grid_to_station(
    pg_client, db, pg_settings, env_location, transport
):
    http, clock, body, calls = transport
    IngestionService(db, pg_settings, http).ingest(env_location.id, "open_meteo_air_quality")
    observed = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(env_location.id)}
    )
    assert observed.status_code == 200 and observed.json()["data"]["measurements"] == []
    grid = pg_client.get(
        "/api/v1/air-quality/current",
        params={"location_id": str(env_location.id), "source_kind": "modelled_estimate"},
    )
    assert grid.status_code == 200, grid.text
    values = grid.json()["data"]["measurements"]
    assert len(values) == 6 and all(v["provenance"]["kind"] == "modelled_estimate" for v in values)
    assert all(v["provenance"]["coordinates"]["latitude"] == 28.5 for v in values)
    assert all(v["provenance"]["station_id"] is None for v in values)
    assert grid.json()["data"]["aqi"] is None
    forecast = pg_client.get(
        "/api/v1/forecast/hourly", params={"location_id": str(env_location.id)}
    )
    assert forecast.status_code == 200, forecast.text
    assert forecast.json()["data"]["kind"] == "external_forecast"
    assert forecast.json()["data"]["issued_at"] is None
    assert len(forecast.json()["data"]["points"]) == 2
    map_data = pg_client.get(
        "/api/v1/geography/stations.geojson", params={"location_id": str(env_location.id)}
    )
    assert map_data.json()["data"]["features"] == []


def test_weather_ingestion_and_history(pg_client, db, pg_settings, env_location):
    clock = Clock()
    body = hourly_payload(clock, "weather")
    http = make_http(pg_settings, clock, lambda r: httpx.Response(200, json=body))
    try:
        result = IngestionService(db, pg_settings, http).ingest(
            env_location.id, "open_meteo_weather"
        )
        assert result["status"] == "succeeded" and count(db, WeatherObservation) == 6
        params = {
            "location_id": str(env_location.id),
            "variable": "temperature",
            "source_kind": "modelled_estimate",
            "start": (clock() - timedelta(days=1)).isoformat(),
            "end": clock().isoformat(),
        }
        response = pg_client.get("/api/v1/weather/history", params=params)
        assert response.status_code == 200, response.text
        assert len(response.json()["data"]) == 2
    finally:
        http.close()


def test_geocoder_resolution_is_verified_and_idempotent(pg_client, db, pg_settings):
    clock = Clock()
    candidate = {
        "id": 987654321,
        "name": "SYNTHETIC GEO CITY",
        "country_code": "IN",
        "latitude": 20,
        "longitude": 75,
        "timezone": "Asia/Kolkata",
    }

    def handler(request):
        return httpx.Response(
            200, json={"results": [candidate]} if request.url.path.endswith("search") else candidate
        )

    http = make_http(pg_settings, clock, handler)
    pg_client.app.state.provider_http = http
    try:
        search = pg_client.get("/api/v1/locations/search", params={"q": "SYNTHETIC"})
        assert search.status_code == 200 and search.json()["data"][0]["provider_id"] == 987654321
        first = pg_client.post("/api/v1/locations/resolve", json={"provider_id": 987654321})
        second = pg_client.post("/api/v1/locations/resolve", json={"provider_id": 987654321})
        assert first.status_code == second.status_code == 201
        assert first.json()["data"]["id"] == second.json()["data"]["id"]
        assert count(db, Location) == 1
    finally:
        http.close()


def test_admin_job_idempotency_and_worker(pg_client, db, pg_settings, env_location, transport):
    from tests.integration.test_postgresql import account

    user_id, headers = account(pg_client)
    body = {"location_id": str(env_location.id), "provider": "open_meteo_air_quality"}
    assert (
        pg_client.post(
            "/api/v1/admin/ingestion-jobs", json=body, headers=headers | {"Idempotency-Key": "test"}
        ).status_code
        == 403
    )
    db.get(User, uuid.UUID(user_id)).role = "admin"
    db.flush()
    first = pg_client.post(
        "/api/v1/admin/ingestion-jobs", json=body, headers=headers | {"Idempotency-Key": "test"}
    )
    assert first.status_code == 202, first.text
    second = pg_client.post(
        "/api/v1/admin/ingestion-jobs", json=body, headers=headers | {"Idempotency-Key": "test"}
    )
    assert second.json()["data"]["id"] == first.json()["data"]["id"]
    changed = pg_client.post(
        "/api/v1/admin/ingestion-jobs",
        json=body | {"past_days": 2},
        headers=headers | {"Idempotency-Key": "test"},
    )
    assert changed.status_code == 409
    db.commit()
    sessions = sessionmaker(
        bind=db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    worker = IngestionWorker(sessions, pg_settings, transport[0])
    result = worker.run_once()
    assert result["status"] == "succeeded", result
    assert worker.run_once() is None
    status = pg_client.get("/api/v1/admin/jobs/" + first.json()["data"]["id"], headers=headers)
    assert status.status_code == 200 and status.json()["data"]["status"] == "succeeded"


def test_job_exhausted_lease_recovery(db, pg_settings, env_location, transport):
    job = Job(
        kind="environment_ingestion",
        payload={},
        idempotency_key="synthetic-exhausted-job",
        status="running",
        run_after=datetime.now(UTC),
        attempts=3,
        max_attempts=3,
        lease_until=datetime.now(UTC) - timedelta(minutes=1),
    )
    db.add(job)
    db.commit()
    sessions = sessionmaker(
        bind=db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    worker = IngestionWorker(sessions, pg_settings, transport[0])
    assert worker.claim() is None
    db.expire_all()
    assert db.get(Job, job.id).status == "dead_letter"


def test_scheduler_is_idempotent_and_explicit(db, env_location):
    from app.workers.scheduler import enqueue_refresh

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    first = enqueue_refresh(
        db, [env_location.id], ["open_meteo_air_quality", "open_meteo_weather"], now=now
    )
    assert len(first) == 2
    assert (
        enqueue_refresh(
            db, [env_location.id], ["open_meteo_air_quality", "open_meteo_weather"], now=now
        )
        == []
    )
    next_hour = enqueue_refresh(
        db, [env_location.id], ["open_meteo_air_quality"], now=now + timedelta(hours=1)
    )
    assert len(next_hour) == 1
    with pytest.raises(ValueError):
        enqueue_refresh(db, [uuid.uuid4()], ["open_meteo_air_quality"], now=now)
