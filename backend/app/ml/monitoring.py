from datetime import UTC, datetime

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.ml.artifacts import load_artifact
from app.ml.datasets import load_dataset
from app.ml.evaluation import metrics, split_chronologically
from app.ml.features import build_features
from app.ml.policy import MLUnavailable, TrainingPolicy
from app.models import (
    AirQualityObservation,
    DatasetVersion,
    ForecastRecord,
    ForecastRun,
    ModelMonitoringRun,
    ModelVersion,
    PredictionScore,
)


def population_stability_index(reference, values):
    reference = np.asarray(reference, dtype=float)
    reference = reference[np.isfinite(reference)]
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    quantiles = (
        np.unique(np.quantile(reference, np.linspace(0, 1, 11))) if len(reference) else np.array([])
    )
    if len(values) < 30 or len(quantiles) < 3:
        return None
    edges = np.r_[-np.inf, quantiles[1:-1], np.inf]
    observed = np.histogram(values, bins=edges)[0].astype(float)
    observed = (observed + 0.5) / (observed.sum() + 0.5 * len(observed))
    expected = np.histogram(reference, bins=edges)[0].astype(float)
    expected = (expected + 0.5) / (expected.sum() + 0.5 * len(expected))
    return float(np.sum((observed - expected) * np.log(observed / expected)))


class MonitoringService:
    def __init__(self, session, settings):
        self.session, self.settings = session, settings

    def evaluate(self, version, *, now=None):
        now = now or datetime.now(UTC)
        model = self.session.scalar(select(ModelVersion).where(ModelVersion.version == version))
        if not model:
            raise MLUnavailable("MODEL_NOT_FOUND", "Model version does not exist")
        _, manifest, _ = load_artifact(model, self.settings)
        points = self.session.execute(
            select(ForecastRecord, ForecastRun)
            .join(ForecastRun, ForecastRun.id == ForecastRecord.run_id)
            .where(ForecastRun.model_version_id == model.id)
            .order_by(ForecastRun.issued_at)
        ).all()
        scored = 0
        for point, run in points:
            if point.valid_at > now:
                continue
            actual = self.session.scalar(
                select(AirQualityObservation)
                .where(
                    AirQualityObservation.series_id == manifest["target_lineage"]["series_id"],
                    AirQualityObservation.observed_at == point.valid_at,
                    AirQualityObservation.retrieved_at <= now,
                    AirQualityObservation.retrieved_at > run.issued_at,
                    AirQualityObservation.value.is_not(None),
                )
                .order_by(AirQualityObservation.revision.desc())
                .limit(1)
            )
            if not actual or set(actual.quality_flags) & {"provider_flagged", "provider_rejected"}:
                continue
            stmt = insert(PredictionScore).values(
                forecast_record_id=point.id,
                observation_id=actual.id,
                model_version_id=model.id,
                evaluated_at=now,
                actual_value=actual.value,
                error=point.value - actual.value,
                target_kind=manifest["target_kind"],
            )
            scored += int(
                self.session.execute(
                    stmt.on_conflict_do_nothing(index_elements=["forecast_record_id"]).returning(
                        PredictionScore.id
                    )
                ).scalar_one_or_none()
                is not None
            )
        observations = list(
            self.session.scalars(
                select(PredictionScore).where(PredictionScore.model_version_id == model.id)
            )
        )
        scores = (
            metrics(
                [s.actual_value for s in observations],
                [s.actual_value + s.error for s in observations],
                mape_min_actual=manifest["policy"]["mape_min_actual"],
            )
            if observations
            else None
        )
        unique_inputs = {
            run.source_metadata["origin_grid_at"]: run.source_metadata["features"]
            for _, run in points
        }
        drift = {}
        if len(unique_inputs) >= 30:
            frame = pd.DataFrame(unique_inputs.values())
            dataset = self.session.get(DatasetVersion, manifest["dataset_version_id"])
            (reference_values, reference_available, _), _ = load_dataset(dataset, self.settings)
            ref_features, ref_labels, eligible = build_features(
                reference_values,
                reference_available,
                manifest["target"],
                manifest["horizon_hours"],
                manifest["timezone"],
                mode="strict" if manifest["mode"] == "strict" else "retrospective",
            )
            positions, _ = split_chronologically(
                ref_features, ref_labels, eligible, TrainingPolicy(**manifest["policy"])
            )
            reference_frame = ref_features.iloc[positions["train"]]
            for name, stats in manifest["statistics"].items():
                drift[name] = {
                    "psi": population_stability_index(reference_frame[name], frame[name]),
                    "missing_fraction": float(frame[name].isna().mean()),
                }
        summary = {
            "status": "available"
            if scores or drift
            else "awaiting_ground_truth_and_monitoring_samples",
            "model_version": version,
            "target_kind": manifest["target_kind"],
            "experimental": not manifest["production_eligible"],
            "prediction_count": len(points),
            "new_scores": scored,
            "scored_prediction_count": len(observations),
            "distinct_hourly_origins": len(unique_inputs),
            "metrics": scores,
            "input_drift": drift or None,
            "drift_status": "available" if drift else "INSUFFICIENT_DISTINCT_MONITORING_ORIGINS",
            "actual_revision_policy": "latest_available_at_first_scoring_then_immutable",
            "limitations": [
                "Modelled-target error is not measured station error.",
                "No automatic promotion, retraining or causal inference from drift.",
            ],
        }
        self.session.add(
            ModelMonitoringRun(model_version_id=model.id, evaluated_at=now, summary=summary)
        )
        self.session.commit()
        return summary
