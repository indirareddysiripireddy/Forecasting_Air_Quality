"""Synthetic numerical fixtures are test-only, never production history or metrics."""

from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd
import pytest

from app.forecasting.aqi import calculate_predicted_aqi
from app.ml.artifacts import load_artifact, seal
from app.ml.datasets import clean_records
from app.ml.evaluation import metrics, split_chronologically
from app.ml.explain import explain
from app.ml.features import build_features
from app.ml.monitoring import population_stability_index
from app.ml.policy import MLUnavailable, TrainingPolicy
from app.ml.training import make_pipeline


def hourly_frame(days=100):
    index = pd.date_range("2025-01-01", periods=days * 24, freq="h", tz="UTC")
    values = pd.DataFrame(
        {
            "pm25": np.arange(len(index), dtype=float) + 10,
            "temperature": 20.0,
            "humidity": 50.0,
            "wind_speed": 3.0,
        },
        index=index,
    )
    available = pd.DataFrame(
        {column: index + pd.Timedelta(10, unit="m") for column in values}, index=index
    )
    return values, available


def test_lags_rolling_and_weather_are_causal():
    values, available = hourly_frame()
    X, labels, eligible = build_features(values, available, "pm25", 6, "Asia/Kolkata")
    origin = X.index[200]
    assert X.loc[origin, "target_lag_1"] == values.pm25.iloc[199]
    assert X.loc[origin, "target_mean_3"] == values.pm25.iloc[197:200].mean()
    assert X.loc[origin, "temperature_lag_1"] == 20
    assert labels.loc[origin] == values.pm25.iloc[206]
    changed = values.copy()
    changed.loc[changed.index > origin, :] = 999999
    after, _, _ = build_features(changed, available, "pm25", 6, "Asia/Kolkata")
    pd.testing.assert_series_equal(X.loc[origin], after.loc[origin])
    assert eligible.loc[origin]


def test_publication_availability_is_enforced():
    values, available = hourly_frame()
    origin = values.index[200]
    available.loc[values.index[199], "pm25"] = origin + pd.Timedelta(3, unit="h")
    strict, _, eligible = build_features(values, available, "pm25", 1, "Asia/Kolkata")
    research, _, _ = build_features(
        values, available, "pm25", 1, "Asia/Kolkata", mode="retrospective"
    )
    assert pd.isna(strict.loc[origin, "target_lag_1"]) and not eligible.loc[origin]
    assert research.loc[origin, "target_lag_1"] == values.pm25.iloc[199]


def test_chronological_splits_purge_target_overlap():
    values, available = hourly_frame()
    features, y, eligible = build_features(values, available, "pm25", 72, "Asia/Kolkata")
    parts, description = split_chronologically(features, y, eligible, TrainingPolicy())
    train, validation, test = [
        features.index[parts[name]] for name in ("train", "validation", "test")
    ]
    assert train.max() + pd.Timedelta(72, unit="h") < validation.min()
    assert validation.max() + pd.Timedelta(72, unit="h") < test.min()
    assert len(test) >= 14 * 24 and len(validation) >= 14 * 24
    assert description["purge_hours"] == 72


def test_insufficient_history_is_honest():
    values, available = hourly_frame(days=10)
    features, y, eligible = build_features(values, available, "pm25", 1, "Asia/Kolkata")
    with pytest.raises(MLUnavailable) as error:
        split_chronologically(features, y, eligible, TrainingPolicy())
    assert error.value.code == "INSUFFICIENT_TRAINING_DATA"


def test_metric_formulas_and_undefined_values():
    result = metrics([0, 1, 2, 4], [0, 1, 3, 2])
    assert result["mae"] == 0.75 and result["rmse"] == pytest.approx(np.sqrt(1.25))
    assert (
        result["mape"] == 50
        and result["mape_n_samples"] == 2
        and result["mape_excluded_count"] == 2
    )
    constant = metrics([1, 1], [2, 2])
    assert constant["r2"] is None and constant["mape"] is None
    with pytest.raises(ValueError):
        metrics([1, np.nan], [1, 2])


def test_imputation_fits_training_partition_only():
    pipeline = make_pipeline("linear_regression", 42, 1)
    train = pd.DataFrame({"x": [1.0, np.nan, 3.0], "weather": [np.nan] * 3})
    pipeline.fit(train, [1.0, 2.0, 3.0])
    before = pipeline.named_steps["imputer"].statistics_.copy()
    pipeline.predict(pd.DataFrame({"x": [10000.0], "weather": [10000.0]}))
    np.testing.assert_array_equal(before, pipeline.named_steps["imputer"].statistics_)
    assert before[0] == 2 and before[1] == 0


def raw_record(value, *, revision=1, latitude=28):
    return {
        "id": str(revision),
        "series_id": "synthetic-series",
        "variable": "pm25",
        "valid_at": "2025-01-01T00:00:00Z",
        "available_at": "2025-01-01T00:10:00Z",
        "value": value,
        "unit": "µg/m³",
        "revision": revision,
        "kind": "modelled_estimate",
        "domain": "air_quality",
        "source_code": "SYNTHETIC_TEST_ONLY",
        "source_url": "https://example.invalid",
        "latitude": latitude,
        "longitude": 77,
        "station_id": None,
        "timestamp_semantics": "instantaneous",
        "quality_flags": "[]",
    }


@pytest.mark.parametrize(
    "flag", ["incomplete_provider_coverage", "provider_flagged", "unknown_quality"]
)
def test_ml_cleaning_withholds_rejected_and_unknown_quality(flag):
    row = raw_record(30)
    row["quality_flags"] = [flag]
    values, _, _ = clean_records([row])
    assert values.pm25.isna().all()


def test_cleaning_preserves_realistic_spikes_and_missing_corrections():
    values, _, _ = clean_records([raw_record(10000)])
    assert values.iloc[0, 0] == 10000
    values, _, quality = clean_records([raw_record(25), raw_record(None, revision=2)])
    assert pd.isna(values.iloc[0, 0]) and quality["duplicate_revisions_removed"] == 1
    with pytest.raises(MLUnavailable):
        clean_records([raw_record(10), raw_record(20, revision=2, latitude=29)])


def test_signed_artifact_roundtrip_and_tamper_rejection(settings, tmp_path):
    configured = settings.model_copy(update={"model_artifact_root": tmp_path})
    directory = tmp_path / "synthetic-test"
    directory.mkdir()
    pipeline = make_pipeline("linear_regression", 42, 1)
    X = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    pipeline.fit(X, [2.0, 4.0, 6.0])
    joblib.dump(pipeline, directory / "pipeline.joblib")
    path, checksum = seal(directory, {"model_version": "synthetic-test"}, configured)
    model = SimpleNamespace(version="synthetic-test", artifact_uri=str(path), checksum=checksum)
    loaded, _, _ = load_artifact(model, configured)
    assert loaded.predict(pd.DataFrame({"x": [4.0]}))[0] == pytest.approx(8)
    with (directory / "pipeline.joblib").open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(MLUnavailable) as error:
        load_artifact(model, configured)
    assert error.value.code == "ARTIFACT_CHECKSUM_MISMATCH"


def test_shap_explains_actual_regressor_output():
    pipeline = make_pipeline("linear_regression", 42, 1)
    X = pd.DataFrame({"x": np.arange(20, dtype=float), "weather": np.sin(np.arange(20))})
    pipeline.fit(X, 3 * X.x + 2 * X.weather)
    result = explain(pipeline, pipeline[:-1].transform(X.iloc[:8]), X.iloc[8:10])
    total = np.asarray(result["base_values"]) + np.asarray(result["contributions"]).sum(axis=1)
    np.testing.assert_allclose(total, pipeline.predict(X.iloc[8:10]), rtol=1e-6)


def test_drift_requires_enough_samples_and_uses_actual_reference_frequencies():
    reference = np.linspace(1, 100, 100)
    assert population_stability_index(reference, reference) == pytest.approx(0)
    assert population_stability_index(reference, reference + 100) > 0
    assert population_stability_index(reference, [1, 2]) is None


def aqi_window():
    return pd.DataFrame(
        {"pm25": 30.0, "pm10": 50.0, "no2": 40.0},
        index=pd.date_range("2025-01-01", periods=24, freq="h", tz="UTC"),
    )


def test_aqi_published_breakpoints_and_complete_window():
    result = calculate_predicted_aqi(
        aqi_window(), timestamp_semantics="interval_average", same_spatial_support=True
    )
    assert result["value"] == 50 and result["category"] == "Good"


@pytest.mark.parametrize("invalid", [-1.0, float("inf"), float("-inf"), "invalid"])
def test_aqi_rejects_invalid_hourly_samples_before_averaging(invalid):
    frame = aqi_window().astype(object)
    # These two samples would otherwise average to the valid 30 breakpoint.
    frame.iloc[0, 0] = invalid
    frame.iloc[1, 0] = 61.0
    result = calculate_predicted_aqi(
        frame, timestamp_semantics="interval_average", same_spatial_support=True
    )
    assert result["value"] is None and result["reason"] == "INVALID_CONCENTRATION"


@pytest.mark.parametrize(
    "case",
    [
        "instantaneous",
        "missing_pollutant",
        "missing_hour",
        "mixed_support",
        "gas_rules",
        "unverified_rounding",
        "out_of_range",
    ],
)
def test_aqi_withheld_when_requirements_are_not_met(case):
    frame = aqi_window()
    semantics = "interval_average"
    same = True
    if case == "instantaneous":
        semantics = "instantaneous"
    if case == "missing_pollutant":
        frame = frame.drop(columns="no2")
    if case == "missing_hour":
        frame = frame.iloc[:-1]
    if case == "mixed_support":
        same = False
    if case == "gas_rules":
        frame["co"] = 1
    if case == "unverified_rounding":
        frame["pm25"] = 30.5
    if case == "out_of_range":
        frame["pm25"] = 1000
    result = calculate_predicted_aqi(
        frame, timestamp_semantics=semantics, same_spatial_support=same
    )
    assert result["status"] == "unavailable" and result["value"] is None
