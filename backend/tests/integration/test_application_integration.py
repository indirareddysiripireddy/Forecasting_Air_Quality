"""Isolated synthetic identities/evidence, rolled back. Never production seeds."""

import uuid

import pytest
from sqlalchemy import func, select

from app.models import AlertEvent, AlertRule, AQIResult, Job, NotificationDelivery, Series, User

from .test_postgresql import account, add_observation
from .test_postgresql import lineage as _lineage
from .test_postgresql import location as _location

pytestmark = pytest.mark.integration


@pytest.fixture
def location(db):
    return _location.__wrapped__(db)


@pytest.fixture
def lineage(db, location):
    return _lineage.__wrapped__(db, location)


def rule_body(location, **values):
    return {
        "location_id": str(location.id),
        "metric": "aqi",
        "threshold": 100,
        "data_kind": "station_observation",
        "channel": "in_app",
        "cooldown_minutes": 60,
        "enabled": True,
        **values,
    }


def test_preferences_profile_persist_and_validate(pg_client, location):
    _, headers = account(pg_client)
    assert pg_client.get("/api/v1/users/me/preferences", headers=headers).status_code == 200
    body = {"theme": "light", "timezone": "UTC", "default_location_id": str(location.id)}
    saved = pg_client.patch("/api/v1/users/me/preferences", json=body, headers=headers)
    assert saved.status_code == 200, saved.text
    assert (
        pg_client.get("/api/v1/users/me/preferences", headers=headers).json()["data"]["timezone"]
        == "UTC"
    )
    assert (
        pg_client.patch(
            "/api/v1/users/me/preferences",
            json={**body, "timezone": "Invalid/Place"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        pg_client.patch(
            "/api/v1/users/me/preferences",
            json={**body, "default_location_id": str(uuid.uuid4())},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        pg_client.patch(
            "/api/v1/users/me", json={"display_name": " Test name "}, headers=headers
        ).json()["data"]["display_name"]
        == "Test name"
    )
    assert (
        pg_client.patch("/api/v1/users/me", json={"role": "admin"}, headers=headers).status_code
        == 422
    )
    assert pg_client.get("/api/v1/users/me/preferences").status_code == 401


def test_create_aqi_alert_and_honest_empty_history(pg_client, location, db):
    _, headers = account(pg_client)
    created = pg_client.post("/api/v1/alerts", json=rule_body(location), headers=headers)
    assert created.status_code == 201, created.text
    data = created.json()["data"]
    assert data["standard_id"] and data["unit"] == "index"
    evaluated = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["data"]["rules"][0]["reason"] == "ELIGIBLE_FRESH_AQI_PAIR_UNAVAILABLE"
    history = pg_client.get("/api/v1/alerts/history", headers=headers)
    assert history.json()["data"] == [] and history.json()["meta"]["status"] == "empty"
    assert db.scalar(select(func.count()).select_from(AQIResult)) == 0
    assert db.scalar(select(func.count()).select_from(AlertEvent)) == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"threshold": 501},
        {"threshold": -1},
        {"threshold": "NaN"},
        {"cooldown_minutes": 2},
        {"channel": "email"},
        {"user_id": str(uuid.uuid4())},
    ],
)
def test_alert_form_validation(pg_client, location, changes):
    _, headers = account(pg_client)
    response = pg_client.post(
        "/api/v1/alerts", json=rule_body(location, **changes), headers=headers
    )
    assert response.status_code == 422, response.text


def test_alert_ownership_and_soft_deletion(pg_client, location, db):
    _, one = account(pg_client)
    created = pg_client.post("/api/v1/alerts", json=rule_body(location), headers=one).json()["data"]
    _, two = account(pg_client, "test-two@example.org")
    assert pg_client.get("/api/v1/alerts", headers=two).json()["data"] == []
    assert (
        pg_client.patch(
            f"/api/v1/alerts/{created['id']}", json=rule_body(location), headers=two
        ).status_code
        == 404
    )
    assert pg_client.delete(f"/api/v1/alerts/{created['id']}", headers=two).status_code == 404
    updated = pg_client.patch(
        f"/api/v1/alerts/{created['id']}", json=rule_body(location, threshold=125), headers=one
    )
    assert updated.status_code == 200 and updated.json()["data"]["threshold"] == 125
    assert pg_client.delete(f"/api/v1/alerts/{created['id']}", headers=one).status_code == 204
    assert pg_client.get("/api/v1/alerts", headers=one).json()["data"] == []
    assert db.get(AlertRule, uuid.UUID(created["id"])).deleted_at is not None


def test_real_evidence_path_deduplicates_and_retains_history(pg_client, location, lineage, db):
    _, headers = account(pg_client)
    add_observation(db, lineage, offset=1, value=5)
    add_observation(db, lineage, value=25)
    created = pg_client.post(
        "/api/v1/alerts", json=rule_body(location, metric="pm25", threshold=20), headers=headers
    )
    assert created.status_code == 201, created.text
    first = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert first.json()["data"]["rules"][0]["status"] == "triggered", first.text
    second = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert second.json()["data"]["rules"][0]["status"] == "duplicate"
    assert db.scalar(select(func.count()).select_from(NotificationDelivery)) == 1
    events = pg_client.get("/api/v1/alerts/history", headers=headers).json()["data"]
    assert events[0]["evidence"]["value"] == 25 and events[0]["delivery_status"] == "sent"
    pg_client.delete(f"/api/v1/alerts/{created.json()['data']['id']}", headers=headers)
    assert len(pg_client.get("/api/v1/alerts/history", headers=headers).json()["data"]) == 1


def test_stale_missing_or_flagged_samples_never_trigger(pg_client, location, lineage, db):
    _, headers = account(pg_client)
    add_observation(db, lineage, offset=4, value=5)
    add_observation(db, lineage, offset=3, value=25)
    pg_client.post(
        "/api/v1/alerts", json=rule_body(location, metric="pm25", threshold=20), headers=headers
    )
    result = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert result.json()["data"]["rules"][0]["status"] == "waiting"
    assert db.scalar(select(func.count()).select_from(AlertEvent)) == 0


def test_public_refresh_queue_idempotency_and_scope(pg_client, location, db):
    first = pg_client.post(f"/api/v1/locations/{location.id}/refresh")
    assert first.status_code == 202, first.text
    jobs = first.json()["data"]["jobs"]
    second = pg_client.post(f"/api/v1/locations/{location.id}/refresh")
    assert second.json()["data"]["jobs"] == jobs
    assert len(jobs) == 2
    status = pg_client.get(
        f"/api/v1/locations/{location.id}/refresh-status", params=[("ids", j) for j in jobs]
    )
    assert status.status_code == 200
    assert all(j["status"] == "queued" for j in status.json()["data"])
    assert db.scalar(select(func.count()).select_from(Job)) == 2
    assert (
        pg_client.get(
            f"/api/v1/locations/{uuid.uuid4()}/refresh-status", params={"ids": jobs[0]}
        ).status_code
        == 404
    )


def test_admin_status_and_audit_are_role_protected(pg_client, location, db):
    user_id, headers = account(pg_client)
    assert pg_client.get("/api/v1/admin/system-status", headers=headers).status_code == 403
    user = db.get(User, uuid.UUID(user_id))
    user.role = "admin"
    db.flush()
    response = pg_client.get("/api/v1/admin/system-status", headers=headers)
    assert response.status_code == 200 and response.json()["data"]["queued_jobs"] == 0
    assert pg_client.get("/api/v1/admin/audit", headers=headers).status_code == 200


def test_modelled_semantic_flags_remain_labelled_and_can_trigger_concentration_rules(
    pg_client, location, lineage, db
):
    _, headers = account(pg_client)
    now, source, station, payload, _ = lineage
    series = Series(
        source_id=source.id,
        location_id=location.id,
        external_key="MODELLED_TEST_ONLY",
        variable_code="pm25",
        canonical_unit="µg/m³",
        domain="air_quality",
        data_kind="modelled_estimate",
        spatial_support="grid",
    )
    db.add(series)
    db.flush()
    modelled = (now, source, station, payload, series)
    old = add_observation(db, modelled, offset=1, value=5)
    current = add_observation(db, modelled, value=25)
    for row in (old, current):
        row.quality_flags = [
            "model_output",
            "provider_hourly_sample_not_aqi_average",
            "unit_converted",
        ]
    db.flush()
    pg_client.post(
        "/api/v1/alerts",
        json=rule_body(location, metric="pm25", threshold=20, data_kind="modelled_estimate"),
        headers=headers,
    )
    result = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert result.json()["data"]["rules"][0]["status"] == "triggered", result.text
    event = pg_client.get("/api/v1/alerts/history", headers=headers).json()["data"][0]
    assert event["evidence"]["kind"] == "modelled_estimate"
    assert "model_output" in event["evidence"]["quality_flags"]


@pytest.mark.parametrize("invalid", [None, "provider_flagged"])
def test_missing_or_provider_flagged_latest_value_cannot_trigger(
    pg_client, location, lineage, db, invalid
):
    _, headers = account(pg_client)
    add_observation(db, lineage, offset=1, value=5)
    row = add_observation(db, lineage, value=25 if invalid else None)
    if invalid:
        row.quality_flags = [invalid]
    db.flush()
    pg_client.post(
        "/api/v1/alerts", json=rule_body(location, metric="pm25", threshold=20), headers=headers
    )
    result = pg_client.post("/api/v1/alerts/evaluate", headers=headers)
    assert result.json()["data"]["rules"][0]["status"] == "waiting"
    assert db.scalar(select(func.count()).select_from(AlertEvent)) == 0
