"""Synthetic station fixtures, isolated in PostgreSQL transactions; never production seeds."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import func, select

from app.ml.datasets import export_dataset
from app.ml.monitoring import MonitoringService
from app.ml.policy import MLUnavailable, TrainingPolicy
from app.ml.prediction import PredictionService
from app.ml.training import TrainingService
from app.models import (
    AirQualityObservation,
    DataSource,
    ForecastRecord,
    IngestionRun,
    Location,
    ModelEvaluationMetric,
    ModelVersion,
    MonitoringStation,
    Series,
    SourcePayload,
    WeatherObservation,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def ml_fixture(db, pg_settings, tmp_path, monkeypatch):
    settings = pg_settings.model_copy(
        update={
            "ml_dataset_root": tmp_path / "datasets",
            "model_artifact_root": tmp_path / "models",
        }
    )
    location = Location(
        name="SYNTHETIC ML CITY",
        country_code="IN",
        latitude=20,
        longitude=75,
        timezone="Asia/Kolkata",
    )
    air = DataSource(
        code="SYNTHETIC_ML_AIR",
        name="Test station source",
        source_url="https://example.invalid",
        attribution="Test only",
    )
    weather = DataSource(
        code="SYNTHETIC_ML_WEATHER",
        name="Test grid weather",
        source_url="https://example.invalid",
        attribution="Test only",
    )
    db.add_all([location, air, weather])
    db.flush()
    station = MonitoringStation(
        source_id=air.id,
        location_id=location.id,
        external_id="synthetic-only",
        name="Test-only station",
        latitude=20,
        longitude=75,
    )
    db.add(station)
    db.flush()
    now = datetime.now(UTC)
    payloads = {}
    for source in (air, weather):
        run = IngestionRun(source_id=source.id, started_at=now, status="succeeded")
        db.add(run)
        db.flush()
        payload = SourcePayload(
            ingestion_run_id=run.id,
            content_hash="e" * 64,
            storage_uri="test-only://payload",
            retrieved_at=now,
        )
        db.add(payload)
        db.flush()
        payloads[source.id] = payload
    origin = now.replace(minute=0, second=0, microsecond=0)
    periods = 31 * 24
    series_map = {}
    for variable, domain, unit in (
        ("pm25", "air_quality", "µg/m³"),
        ("pm10", "air_quality", "µg/m³"),
        ("no2", "air_quality", "µg/m³"),
        ("temperature", "weather", "°C"),
        ("humidity", "weather", "%"),
        ("wind_speed", "weather", "m/s"),
    ):
        source = air if domain == "air_quality" else weather
        series = Series(
            source_id=source.id,
            location_id=location.id,
            station_id=station.id if domain == "air_quality" else None,
            external_key=f"synthetic-{variable}",
            variable_code=variable,
            canonical_unit=unit,
            domain=domain,
            data_kind="station_observation" if domain == "air_quality" else "modelled_estimate",
            spatial_support="station" if domain == "air_quality" else "grid",
            grid_metadata={"latitude": 20, "longitude": 75},
        )
        db.add(series)
        db.flush()
        series_map[variable] = series
        observations = []
        for index in range(periods):
            stamp = origin - timedelta(hours=periods - index)
            value = (
                50 + 10 * np.sin(index * 2 * np.pi / 24) + 0.01 * index
                if domain == "air_quality"
                else {"temperature": 20, "humidity": 50, "wind_speed": 3}[variable]
            )
            model = AirQualityObservation if domain == "air_quality" else WeatherObservation
            observations.append(
                model(
                    series_id=series.id,
                    payload_id=payloads[source.id].id,
                    period_start=stamp - timedelta(hours=1),
                    period_end=stamp,
                    observed_at=stamp,
                    retrieved_at=stamp + timedelta(minutes=10),
                    value=float(value),
                    raw_unit=unit,
                    latitude=20,
                    longitude=75,
                    timestamp_semantics="interval_average",
                    quality_flags=[],
                )
            )
        db.add_all(observations)
        db.flush()
    dataset = export_dataset(
        db,
        settings,
        location.id,
        air_source=air.code,
        kind="station_observation",
        weather_source=weather.code,
    )
    monkeypatch.setattr("app.ml.training.plot_experiment", lambda *args, **kwargs: None)
    policy = TrainingPolicy(min_history_days=14, min_train_days=5, min_holdout_days=1)
    return settings, location, dataset, series_map, payloads[air.id], policy, now


def train_test_scope(db, fixture):
    settings, location, dataset, series, payload, policy, now = fixture
    report = TrainingService(db, settings, policy).train(
        dataset.id, targets=["pm25"], horizons=[1], mode="strict"
    )
    assert report["status"] == "succeeded", report
    return report


def test_training_persistence_metrics_and_reuse(db, ml_fixture):
    train_test_scope(db, ml_fixture)
    assert db.scalar(select(func.count()).select_from(ModelVersion)) == 3
    assert db.scalar(select(func.count()).select_from(ModelEvaluationMetric)) == 36
    models = list(db.scalars(select(ModelVersion)))
    assert {m.model_details["algorithm"] for m in models} == {
        "linear_regression",
        "random_forest",
        "xgboost",
    }
    assert sum(m.model_details["selected_on_validation"] for m in models) == 1
    for model in models:
        assert model.training_run.status == "succeeded"
        assert model.model_details["shap_status"] == "available"
    again = train_test_scope(db, ml_fixture)
    assert again["scopes"][0]["reused_existing_experiment"]
    assert db.scalar(select(func.count()).select_from(ModelVersion)) == 3


def test_prediction_api_has_opt_in_persistence_and_no_fake_horizons(db, pg_client, ml_fixture):
    train_test_scope(db, ml_fixture)
    settings, location, *_ = ml_fixture
    pg_client.app.state.settings = settings
    params = {"location_id": str(location.id), "horizon_hours": 1}
    default = pg_client.get("/api/v1/forecast/model", params=params)
    assert default.status_code == 200 and default.json()["data"] is None
    experimental = pg_client.get("/api/v1/forecast/model", params=params | {"experimental": "true"})
    assert experimental.status_code == 200, experimental.text
    data = experimental.json()["data"]
    assert data["kind"] == "ml_prediction" and data["value"] >= 0
    again = pg_client.get(
        "/api/v1/forecast/model", params=params | {"experimental": "true"}
    ).json()["data"]
    assert again["forecast_run_id"] == data["forecast_run_id"] and again["cached"]
    unsupported = pg_client.get(
        "/api/v1/forecast/model", params=params | {"horizon_hours": 2, "experimental": "true"}
    )
    assert (
        unsupported.json()["meta"]["status"] == "unavailable" and unsupported.json()["data"] is None
    )
    assert db.scalar(select(func.count()).select_from(ForecastRecord)) == 1
    metrics_response = pg_client.get(
        "/api/v1/models/metrics", params={"target": "pm25", "horizon_hours": 1}
    )
    assert metrics_response.status_code == 200 and len(metrics_response.json()["data"]) == 12
    report = pg_client.get("/api/v1/models/" + data["model_version"] + "/report")
    assert report.status_code == 200 and report.json()["data"]["target"] == "pm25"
    explanation = pg_client.get(
        "/api/v1/models/" + data["model_version"] + "/explanations",
        params={"forecast_record_id": data["forecast_record_id"]},
    )
    assert explanation.status_code == 200 and explanation.json()["data"]["status"] == "available"
    bulk = pg_client.post(
        "/api/v1/predictions",
        json={
            "location_id": str(location.id),
            "targets": ["pm25"],
            "horizons": [1, 2],
            "experimental": True,
        },
    )
    assert bulk.status_code == 200 and len(bulk.json()["data"]["predictions"]) == 1
    assert (
        bulk.json()["meta"]["status"] == "partial" and len(bulk.json()["data"]["unavailable"]) == 1
    )
    backtest = pg_client.get(
        "/api/v1/models/" + data["model_version"] + "/predictions", params={"limit": 3}
    )
    assert backtest.status_code == 200 and len(backtest.json()["data"]["points"]) == 3
    monitoring = pg_client.get("/api/v1/models/" + data["model_version"] + "/monitoring")
    assert monitoring.status_code == 200 and monitoring.json()["data"] is None
    from app.models import User
    from tests.integration.test_postgresql import account

    user_id, headers = account(pg_client)
    db.get(User, uuid.UUID(user_id)).role = "admin"
    db.flush()
    listed = pg_client.get("/api/v1/admin/training-runs", headers=headers)
    assert listed.status_code == 200 and len(listed.json()["data"]) == 3
    retired = pg_client.patch(
        "/api/v1/admin/models/" + data["model_version"], json={"status": "retired"}, headers=headers
    )
    assert retired.status_code == 200 and retired.json()["data"]["status"] == "retired"


def test_monitoring_scores_only_later_ground_truth_and_is_idempotent(db, ml_fixture):
    train_test_scope(db, ml_fixture)
    settings, location, dataset, series, payload, policy, now = ml_fixture
    result = PredictionService(db, settings).predict(
        location.id, "pm25", 1, experimental=True, now=now
    )
    early = MonitoringService(db, settings).evaluate(result["model_version"], now=now)
    assert early["metrics"] is None and early["input_drift"] is None
    point = db.get(ForecastRecord, uuid.UUID(result["forecast_record_id"]))
    actual = AirQualityObservation(
        series_id=series["pm25"].id,
        payload_id=payload.id,
        period_start=point.valid_at - timedelta(hours=1),
        period_end=point.valid_at,
        observed_at=point.valid_at,
        retrieved_at=point.valid_at + timedelta(minutes=10),
        value=point.value + 2,
        raw_unit="µg/m³",
        latitude=20,
        longitude=75,
        timestamp_semantics="interval_average",
        quality_flags=[],
    )
    db.add(actual)
    db.flush()
    later = MonitoringService(db, settings).evaluate(
        result["model_version"], now=now + timedelta(hours=3)
    )
    assert later["scored_prediction_count"] == 1 and later["metrics"]["mae"] == pytest.approx(2)
    repeat = MonitoringService(db, settings).evaluate(
        result["model_version"], now=now + timedelta(hours=3)
    )
    assert repeat["new_scores"] == 0 and repeat["scored_prediction_count"] == 1


def test_insufficient_default_policy_registers_no_fake_models(db, ml_fixture):
    settings, location, dataset, *_ = ml_fixture
    report = TrainingService(db, settings).train(
        dataset.id, targets=["pm25"], horizons=[1], mode="strict"
    )
    assert (
        report["status"] == "unavailable"
        and report["scopes"][0]["error_code"] == "INSUFFICIENT_TRAINING_DATA"
    )
    assert db.scalar(select(func.count()).select_from(ModelVersion)) == 0


def test_missing_snapshot_and_tampered_artifact_fail_honestly(db, ml_fixture):
    train_test_scope(db, ml_fixture)
    settings, location, *_ = ml_fixture
    model = db.scalar(
        select(ModelVersion).where(
            ModelVersion.model_details["selected_on_validation"].as_boolean().is_(True)
        )
    )
    from pathlib import Path

    path = Path(model.artifact_uri).parent / "pipeline.joblib"
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(MLUnavailable) as error:
        PredictionService(db, settings).predict(location.id, "pm25", 1, experimental=True)
    assert error.value.code == "ARTIFACT_CHECKSUM_MISMATCH"


def test_training_api_ownership_and_worker_insufficient_data(db, pg_client, ml_fixture):
    from sqlalchemy.orm import sessionmaker

    from app.ml.worker import MLWorker
    from app.models import User
    from tests.integration.test_postgresql import account

    settings, location, dataset, *_ = ml_fixture
    pg_client.app.state.settings = settings
    user_id, headers = account(pg_client)
    body = {
        "dataset_version_id": str(dataset.id),
        "targets": ["pm25"],
        "horizons": [1],
        "mode": "strict",
    }
    assert (
        pg_client.post(
            "/api/v1/admin/training-jobs",
            json=body,
            headers=headers | {"Idempotency-Key": "test-ml"},
        ).status_code
        == 403
    )
    db.get(User, uuid.UUID(user_id)).role = "admin"
    db.flush()
    first = pg_client.post(
        "/api/v1/admin/training-jobs", json=body, headers=headers | {"Idempotency-Key": "test-ml"}
    )
    assert first.status_code == 202, first.text
    repeat = pg_client.post(
        "/api/v1/admin/training-jobs", json=body, headers=headers | {"Idempotency-Key": "test-ml"}
    )
    assert repeat.json()["data"]["id"] == first.json()["data"]["id"]
    db.commit()
    sessions = sessionmaker(
        bind=db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    result = MLWorker(sessions, settings, None).run_once()
    assert (
        result["status"] == "dead_letter" and result["error_code"] == "INSUFFICIENT_TRAINING_DATA"
    )
    assert db.scalar(select(func.count()).select_from(ModelVersion)) == 0


def test_relaxed_test_policy_cannot_enable_production(db, pg_client, ml_fixture):
    from app.models import User
    from tests.integration.test_postgresql import account

    train_test_scope(db, ml_fixture)
    settings, *_ = ml_fixture
    pg_client.app.state.settings = settings
    model = db.scalar(
        select(ModelVersion).where(
            ModelVersion.model_details["selected_on_validation"].as_boolean().is_(True)
        )
    )
    assert not model.model_details["production_eligible"]
    identifier, headers = account(pg_client)
    db.get(User, uuid.UUID(identifier)).role = "admin"
    db.flush()
    response = pg_client.patch(
        "/api/v1/admin/models/" + model.version, json={"status": "active"}, headers=headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESEARCH_MODEL_CANNOT_BE_PROMOTED"


def test_dataset_provenance_cannot_be_relabelled(db, ml_fixture):
    from pathlib import Path

    from app.ml.datasets import load_dataset

    settings, location, dataset, *_ = ml_fixture
    path = Path(dataset.manifest_uri)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["target_kind"] = "modelled_estimate"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(MLUnavailable) as error:
        load_dataset(dataset, settings)
    assert error.value.code == "DATASET_PROVENANCE_MISMATCH"
