import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pandas as pd
from sqlalchemy import func, select

from app.forecasting.aqi import calculate_predicted_aqi, unavailable
from app.ml.artifacts import load_artifact
from app.ml.datasets import clean_records, source_rows
from app.ml.features import build_features
from app.ml.policy import MLUnavailable
from app.ml.training import predict_nonnegative
from app.models import AirQualityObservation, ForecastRecord, ForecastRun, Location, ModelVersion
from app.services.quality import rejected_flags


class PredictionService:
    def __init__(self, session, settings):
        self.session, self.settings = session, settings

    def select_model(self, location_id, target, horizon, experimental, model_version):
        statement = select(ModelVersion).where(
            ModelVersion.location_id == location_id,
            ModelVersion.target == target,
            ModelVersion.horizon_hours == horizon,
        )
        if model_version:
            statement = statement.where(ModelVersion.version == model_version)
        else:
            statement = statement.where(
                ModelVersion.model_details["selected_on_validation"].as_boolean().is_(True)
            )
        if not experimental:
            statement = statement.where(
                ModelVersion.status == "active",
                ModelVersion.model_details["production_eligible"].as_boolean().is_(True),
            )
        model = self.session.scalar(statement.order_by(ModelVersion.created_at.desc()).limit(1))
        if not model:
            raise MLUnavailable(
                "NO_ELIGIBLE_OPERATIONAL_MODEL"
                if not experimental
                else "MODEL_OR_HORIZON_NOT_TRAINED",
                "No eligible model is available for this location, target and lead hour",
            )
        if model.status == "retired":
            raise MLUnavailable("MODEL_RETIRED", "Model version has been retired")
        return model

    def aqi_for_batch(self, results):
        if not results:
            return [unavailable("NO_ELIGIBLE_ML_PREDICTIONS")]
        runs = {
            item["forecast_run_id"]: self.session.get(ForecastRun, item["forecast_run_id"])
            for item in results
        }
        if any(
            run.source_metadata["timestamp_semantics"] != "interval_average"
            for run in runs.values()
        ):
            return [unavailable("VERIFIED_HOURLY_AVERAGING_REQUIRED")]
        supports = {
            (
                run.station_id,
                run.source_metadata["target_lineage"].get("latitude"),
                run.source_metadata["target_lineage"].get("longitude"),
            )
            for run in runs.values()
        }
        origin = pd.Timestamp(next(iter(runs.values())).source_metadata["origin_grid_at"])
        cutoff = min(run.feature_cutoff_at for run in runs.values())
        targets = sorted({item["pollutant"] for item in results})
        outputs = []
        for horizon in sorted({item["horizon_hours"] for item in results}):
            end = origin + pd.Timedelta(horizon, unit="h")
            index = pd.date_range(end - pd.Timedelta(23, unit="h"), end, freq="h")
            frame = pd.DataFrame(index=index, columns=targets, dtype=float)
            for target in targets:
                run = next(
                    run
                    for run in runs.values()
                    if run.source_metadata["target_lineage"]["series_id"]
                    and any(
                        item["pollutant"] == target and item["forecast_run_id"] == str(run.id)
                        for item in results
                    )
                )
                observations = self.session.scalars(
                    select(AirQualityObservation)
                    .where(
                        AirQualityObservation.series_id == run.source_metadata["target_series_id"],
                        AirQualityObservation.observed_at >= index[0],
                        AirQualityObservation.observed_at <= origin,
                        AirQualityObservation.retrieved_at <= cutoff,
                    )
                    .order_by(AirQualityObservation.revision)
                ).all()
                for observation in observations:
                    if observation.observed_at in frame.index and not rejected_flags(
                        observation.quality_flags, run.source_metadata["target_kind"]
                    ):
                        frame.loc[observation.observed_at, target] = observation.value
            for item in results:
                stamp = pd.Timestamp(item["valid_at"])
                if stamp in frame.index:
                    frame.loc[stamp, item["pollutant"]] = item["value"]
            output = calculate_predicted_aqi(
                frame,
                timestamp_semantics="interval_average",
                same_spatial_support=len(supports) == 1,
            )
            outputs.append({"valid_at": end.isoformat(), **output})
        return outputs

    def predict(
        self, location_id, target, horizon, *, experimental=False, model_version=None, now=None
    ):
        now = now or datetime.now(UTC)
        location = self.session.get(Location, location_id)
        if not location:
            raise MLUnavailable("LOCATION_NOT_FOUND", "Prediction location does not exist")
        model = self.select_model(location_id, target, horizon, experimental, model_version)
        pipeline, manifest, directory = load_artifact(model, self.settings)
        origin = pd.Timestamp(now).floor("h")
        rows = source_rows(
            self.session,
            location_id,
            manifest["air_source"],
            manifest["target_kind"],
            "air_quality",
            start=now - timedelta(days=9),
            as_of=now,
        )
        rows += source_rows(
            self.session,
            location_id,
            manifest["weather_source"],
            "modelled_estimate",
            "weather",
            start=now - timedelta(days=9),
            as_of=now,
        )
        values, available, quality = clean_records(rows)
        if (
            target not in values
            or quality["lineage"][target]["series_id"] != manifest["target_lineage"]["series_id"]
        ):
            raise MLUnavailable(
                "MODEL_SOURCE_SCOPE_MISMATCH", "Model input source/station/grid changed"
            )
        end = values.index[values[target].notna()].max() if values[target].notna().any() else None
        if end is None or pd.Timestamp(now) - end > pd.Timedelta(2, unit="h"):
            raise MLUnavailable(
                "STALE_OR_MISSING_INPUTS", "Recent target measurements are unavailable or stale"
            )
        index = pd.date_range(
            values.index.min(), max(origin, values.index.max()), freq="h", tz="UTC"
        )
        values, available = values.reindex(index), available.reindex(index)
        features, _, eligible = build_features(
            values,
            available,
            target,
            horizon,
            manifest["timezone"],
            mode="strict",
            availability_cutoff=now,
        )
        if origin not in features.index or not eligible.loc[origin]:
            raise MLUnavailable(
                "INSUFFICIENT_LAG_HISTORY", "Required causal lag values are unavailable"
            )
        row = features.loc[[origin]]
        if list(row.columns) != manifest["features"]:
            raise MLUnavailable(
                "FEATURE_SCHEMA_MISMATCH", "Prediction feature schema differs from training"
            )
        feature_values = {
            name: float(value) if pd.notna(value) else None for name, value in row.iloc[0].items()
        }
        identity = hashlib.sha256(
            json.dumps([model.version, origin.isoformat(), feature_values], sort_keys=True).encode()
        ).hexdigest()
        lock = int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8], "big", signed=True)
        self.session.execute(select(func.pg_advisory_xact_lock(lock)))
        existing = self.session.scalar(
            select(ForecastRun).where(
                ForecastRun.model_version_id == model.id,
                ForecastRun.source_metadata["inference_key"].as_string() == identity,
            )
        )
        if existing:
            point = self.session.scalar(
                select(ForecastRecord).where(ForecastRecord.run_id == existing.id)
            )
            return self.response(existing, point, model, cached=True)
        prediction, clipped = predict_nonnegative(pipeline, row)
        metadata = {
            "inference_key": identity,
            "origin_grid_at": origin.isoformat(),
            "features": feature_values,
            "target_kind": manifest["target_kind"],
            "evaluation_mode": manifest["mode"],
            "experimental": model.status != "active" or not manifest["production_eligible"],
            "target_series_id": manifest["target_lineage"]["series_id"],
            "timestamp_semantics": manifest["target_lineage"]["timestamp_semantics"],
            "target_lineage": manifest["target_lineage"],
            "missing_features": [name for name, value in feature_values.items() if value is None],
            "aqi": unavailable(
                "VERIFIED_HOURLY_AVERAGING_REQUIRED"
                if manifest["target_lineage"]["timestamp_semantics"] != "interval_average"
                else "COMPLETE_MULTI_POLLUTANT_FORECAST_WINDOW_REQUIRED"
            ),
        }
        run = ForecastRun(
            location_id=location_id,
            station_id=UUID(manifest["target_lineage"]["station_id"])
            if manifest["target_lineage"].get("station_id")
            else None,
            model_version_id=model.id,
            kind="ml_prediction",
            issued_at=now,
            available_at=now,
            feature_cutoff_at=now,
            source_metadata=metadata,
        )
        self.session.add(run)
        self.session.flush()
        point = ForecastRecord(
            run_id=run.id,
            pollutant_or_weather_code=target,
            valid_at=(origin + pd.Timedelta(horizon, unit="h")).to_pydatetime(),
            horizon_hours=horizon,
            value=float(prediction[0]),
            unit=manifest["target_lineage"]["unit"],
            quality_flags=(
                ["research_model_not_station_validated"]
                if manifest["mode"] == "retrospective_research"
                else []
            )
            + (["nonnegative_clipping_applied"] if clipped else [])
            + (["features_imputed"] if metadata["missing_features"] else []),
        )
        self.session.add(point)
        self.session.commit()
        return self.response(run, point, model, cached=False)

    @staticmethod
    def response(run, point, model, *, cached):
        meta = run.source_metadata
        return {
            "status": "available",
            "kind": "ml_prediction",
            "forecast_run_id": str(run.id),
            "forecast_record_id": str(point.id),
            "location_id": str(run.location_id),
            "model_version": model.version,
            "algorithm": model.model_details.get("algorithm"),
            "issued_at": run.issued_at.isoformat(),
            "origin_at": meta["origin_grid_at"],
            "lead_reference": "hourly_grid_origin",
            "feature_cutoff_at": run.feature_cutoff_at.isoformat(),
            "valid_at": point.valid_at.isoformat(),
            "horizon_hours": point.horizon_hours,
            "pollutant": point.pollutant_or_weather_code,
            "value": point.value,
            "unit": point.unit,
            "training_target_kind": meta["target_kind"],
            "evaluation_mode": meta["evaluation_mode"],
            "experimental": meta["experimental"],
            "quality_flags": point.quality_flags
            + (
                ["selected_model_did_not_beat_naive_validation"]
                if model.model_details.get("selected_on_validation")
                and not model.model_details.get("beats_best_naive_validation")
                else []
            ),
            "missing_features": meta["missing_features"],
            "aqi": meta["aqi"],
            "cached": cached,
            "limitations": [
                "No prediction interval is claimed.",
                "Research models forecast modelled concentrations; station-ground-truth accuracy is unverified.",
            ]
            if meta["evaluation_mode"] == "retrospective_research"
            else ["No prediction interval is claimed."],
        }
