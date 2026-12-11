from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event

from app.models import AirQualityObservation, Series, User
from app.repositories.read import ReadRepository
from app.schemas import CurrentQuery

from .test_postgresql import account, add_observation
from .test_postgresql import lineage as _lineage
from .test_postgresql import location as _location

pytestmark = pytest.mark.integration


def test_provider_catalog_map_configuration_and_protected_ingestion_log(pg_client, db):
    import uuid

    sources = pg_client.get("/api/v1/sources")
    assert sources.status_code == 200
    assert len(sources.json()["data"]) >= 4
    config = pg_client.get("/api/v1/geography/map-config")
    assert config.status_code == 200
    assert config.json()["data"]["tile_prefetch_allowed"] is False
    assert "OpenStreetMap" in config.json()["data"]["attribution"]
    assert pg_client.get("/api/v1/admin/ingestion-status").status_code == 401
    user_id, headers = account(pg_client)
    assert pg_client.get("/api/v1/admin/ingestion-status", headers=headers).status_code == 403
    db.get(User, uuid.UUID(user_id)).role = "admin"
    db.flush()
    logs = pg_client.get("/api/v1/admin/ingestion-status", headers=headers)
    assert logs.status_code == 200 and logs.json()["data"] == []


@pytest.fixture
def location(db):
    return _location.__wrapped__(db)


@pytest.fixture
def lineage(db, location):
    return _lineage.__wrapped__(db, location)


@pytest.mark.parametrize(
    "flag", ["provider_flagged", "incomplete_provider_coverage", "unrecognized_quality"]
)
def test_rejected_values_are_not_rendered_as_available(pg_client, db, location, lineage, flag):
    row = add_observation(db, lineage, value=25)
    row.quality_flags = [flag]
    db.flush()
    response = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(location.id)}
    )
    point = response.json()["data"]["measurements"][0]
    assert point["value"] is None and point["status"] == "rejected"
    assert point["quality_flags"] == [flag] and point["reason"] == "PROVIDER_QUALITY_REJECTED"
    assert response.json()["meta"]["status"] == "unavailable"
    assert db.get(AirQualityObservation, row.id).value == 25


def test_unknown_averaging_is_not_claimed_as_verified(pg_client, db, location, lineage):
    row = add_observation(db, lineage)
    row.timestamp_semantics = None
    db.flush()
    point = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(location.id)}
    ).json()["data"]["measurements"][0]
    assert point["timestamp_semantics"] == "unknown"


def test_future_retrieval_correction_is_not_visible_yet(pg_client, db, location, lineage):
    old = add_observation(db, lineage, value=12)
    future = add_observation(db, lineage, value=999, revision=2)
    future.retrieved_at = datetime.now(UTC) + timedelta(hours=1)
    db.flush()
    response = pg_client.get(
        "/api/v1/air-quality/current", params={"location_id": str(location.id)}
    )
    assert response.json()["data"]["measurements"][0]["id"] == str(old.id)
    response = pg_client.get(
        "/api/v1/air-quality/history",
        params={
            "location_id": str(location.id),
            "pollutant": "pm25",
            "start": (old.period_end - timedelta(days=1)).isoformat(),
            "end": (old.period_end + timedelta(seconds=1)).isoformat(),
        },
    )
    assert len(response.json()["data"]) == 1 and response.json()["data"][0]["value"] == 12


def test_current_reads_many_series_with_bounded_queries(db, location, lineage):
    now, source, station, payload, _ = lineage
    for index in range(20):
        series = Series(
            source_id=source.id,
            location_id=location.id,
            station_id=station.id,
            external_key=f"PHASE7_TEST_ONLY_{index}",
            variable_code="pm25",
            canonical_unit="µg/m³",
            domain="air_quality",
            data_kind="station_observation",
            spatial_support="station",
        )
        db.add(series)
        db.flush()
        add_observation(db, (now, source, station, payload, series), value=index + 1)
        # Latest null correction must not revive the older value.
        if index == 0:
            add_observation(db, (now, source, station, payload, series), value=None, revision=2)
    db.flush()
    calls = []
    bind = db.get_bind()

    def count(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            calls.append(statement)

    event.listen(bind, "before_cursor_execute", count)
    try:
        air, weather = ReadRepository(db).current(
            CurrentQuery(location_id=location.id), datetime.now(UTC)
        )
        assert len(air) == 20 and not weather
        assert sum(r.value is None for r in air) == 1
        assert len(calls) <= 2
        # Eager relationships must not issue one query per returned series.
        for row in air:
            assert row.series.source.name and row.series.station.name
        assert len(calls) <= 2
    finally:
        event.remove(bind, "before_cursor_execute", count)
