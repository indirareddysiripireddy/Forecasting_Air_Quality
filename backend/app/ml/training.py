import hashlib
import json
import subprocess
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select
from xgboost import XGBRegressor

from app.ml.artifacts import json_parameters, load_artifact, seal, versions, write_json
from app.ml.datasets import load_dataset
from app.ml.evaluation import describe_eda, metrics, split_chronologically
from app.ml.explain import explain
from app.ml.features import build_features
from app.ml.plots import plot_experiment
from app.ml.policy import FEATURE_SCHEMA, HORIZONS, TARGETS, MLUnavailable, TrainingPolicy
from app.models import DatasetVersion, ModelEvaluationMetric, ModelVersion, TrainingRun

ALGORITHMS = ("linear_regression", "random_forest", "xgboost")


def make_pipeline(algorithm, seed, threads):
    estimators = {
        "linear_regression": lambda: LinearRegression(),
        "random_forest": lambda: RandomForestRegressor(
            n_estimators=80, max_depth=10, min_samples_leaf=3, random_state=seed, n_jobs=threads
        ),
        "xgboost": lambda: XGBRegressor(
            n_estimators=120,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=seed,
            n_jobs=threads,
        ),
    }
    return Pipeline(
        [
            (
                "imputer",
                SimpleImputer(strategy="median", keep_empty_features=True, add_indicator=True),
            ),
            ("scaler", StandardScaler() if algorithm == "linear_regression" else "passthrough"),
            ("regressor", estimators[algorithm]()),
        ]
    )


def predict_nonnegative(pipeline, features):
    raw = np.asarray(pipeline.predict(features), dtype=float)
    if not np.isfinite(raw).all():
        raise MLUnavailable("NONFINITE_MODEL_OUTPUT", "The regressor returned invalid predictions")
    return np.maximum(raw, 0), int((raw < 0).sum())


def code_revision():
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else "uncommitted-workspace"


class TrainingService:
    def __init__(self, session, settings, policy=None):
        self.session, self.settings = session, settings
        self.policy = policy or TrainingPolicy()

    def train(
        self, dataset_id, *, targets=("pm25", "pm10"), horizons=HORIZONS, mode="strict", job_id=None
    ):
        if (
            mode not in {"strict", "retrospective_research"}
            or not set(targets) <= set(TARGETS)
            or not all(1 <= h <= 72 for h in horizons)
        ):
            raise MLUnavailable("INVALID_TRAINING_REQUEST", "Unsupported training configuration")
        dataset = self.session.get(DatasetVersion, dataset_id)
        if not dataset:
            raise MLUnavailable("DATASET_NOT_FOUND", "Dataset version does not exist")
        (values, available, quality), manifest = load_dataset(dataset, self.settings)
        results = []
        for target in targets:
            for horizon in sorted(set(horizons)):
                print(f"Training {target} lead={horizon} mode={mode}", flush=True)
                try:
                    results.append(
                        self.train_scope(
                            dataset,
                            values,
                            available,
                            quality,
                            manifest,
                            target,
                            horizon,
                            mode,
                            job_id,
                        )
                    )
                except MLUnavailable as exc:
                    results.append(
                        {
                            "target": target,
                            "horizon_hours": horizon,
                            "status": "unavailable",
                            "error_code": exc.code,
                            "reason": exc.message,
                            "details": exc.details,
                        }
                    )
        report = {
            "dataset_version_id": str(dataset.id),
            "dataset_checksum": dataset.checksum,
            "mode": mode,
            "generated_at": datetime.now(UTC).isoformat(),
            "policy": self.policy.to_dict(),
            "scopes": results,
            "status": "succeeded"
            if all(r["status"] == "trained" for r in results)
            else "partial"
            if any(r["status"] == "trained" for r in results)
            else "unavailable",
            "production_promotion_allowed": False if mode == "retrospective_research" else None,
        }
        path = (
            Path(self.settings.ml_dataset_root) / dataset.checksum / f"training_summary_{mode}.json"
        )
        write_json(path, report)
        return report

    def train_scope(
        self, dataset, values, available, quality, manifest, target, horizon, mode, job_id
    ):
        if target not in values or quality["coverage"].get(target, 0) < self.policy.min_coverage:
            raise MLUnavailable(
                "INSUFFICIENT_TRAINING_DATA", "Target lacks the required historical coverage"
            )
        if mode == "retrospective_research" and manifest["target_kind"] != "modelled_estimate":
            raise MLUnavailable(
                "INVALID_TRAINING_REQUEST",
                "Retrospective research mode is explicitly scoped to modelled-history targets",
            )
        features, labels, eligible = build_features(
            values,
            available,
            target,
            horizon,
            manifest["timezone"],
            mode="retrospective" if mode == "retrospective_research" else "strict",
        )
        positions, splits = split_chronologically(
            features, labels, eligible, self.policy, max_horizon=max(HORIZONS)
        )
        scope_key = hashlib.sha256(
            json.dumps(
                [
                    dataset.checksum,
                    target,
                    horizon,
                    mode,
                    FEATURE_SCHEMA,
                    self.policy.to_dict(),
                    {
                        name: json_parameters(
                            make_pipeline(name, self.policy.seed, self.settings.ml_threads)
                            .named_steps["regressor"]
                            .get_params()
                        )
                        for name in ALGORITHMS
                    },
                    versions(),
                ],
                sort_keys=True,
            ).encode()
        ).hexdigest()[:20]
        old = list(
            self.session.scalars(
                select(ModelVersion).where(ModelVersion.version.like(f"{scope_key}-%"))
            )
        )
        if len(old) == len(ALGORITHMS):
            for saved in old:
                load_artifact(saved, self.settings)
            return {
                "target": target,
                "horizon_hours": horizon,
                "status": "trained",
                "reused_existing_experiment": True,
                "models": [
                    {
                        "version": m.version,
                        "algorithm": m.model_details.get("algorithm"),
                        "selected": m.model_details.get("selected_on_validation", False),
                    }
                    for m in old
                ],
            }
        X = {name: features.iloc[idx] for name, idx in positions.items()}
        y = {name: labels.iloc[idx].to_numpy(dtype=float) for name, idx in positions.items()}
        comparison = {}
        for name, column in (("persistence", "target_lag_1"), ("seasonal_naive", "target_lag_24")):
            comparison[name] = {
                split: metrics(
                    y[split],
                    X[split][column].to_numpy(),
                    mape_min_actual=self.policy.mape_min_actual,
                )
                for split in positions
            }
        trained = {}
        raw_test = {}
        run_rows = {}
        durations = {}
        cv_results = {}
        for algorithm in ALGORITHMS:
            config = {
                "target": target,
                "horizon_hours": horizon,
                "mode": mode,
                "policy": self.policy.to_dict(),
                "feature_schema": FEATURE_SCHEMA,
                "splits": splits,
                "algorithm_parameters": make_pipeline(
                    algorithm, self.policy.seed, self.settings.ml_threads
                )
                .named_steps["regressor"]
                .get_params(),
            }
            run = TrainingRun(
                dataset_version_id=dataset.id,
                job_id=job_id,
                algorithm=algorithm,
                configuration=json_parameters(config),
                random_seed=self.policy.seed,
                started_at=datetime.now(UTC),
                status="running",
                code_revision=code_revision(),
                environment_uri="pending",
            )
            self.session.add(run)
            self.session.commit()
            started = time.perf_counter()
            try:
                # Walk-forward checks are development-only; test labels are not inspected here.
                folds = []
                splitter = TimeSeriesSplit(
                    n_splits=3,
                    gap=self.policy.purge_hours,
                    test_size=min(168, len(X["train"]) // 6),
                )
                for train_idx, val_idx in splitter.split(X["train"]):
                    fold = make_pipeline(algorithm, self.policy.seed, self.settings.ml_threads)
                    fold.fit(X["train"].iloc[train_idx], y["train"][train_idx])
                    forecast, _ = predict_nonnegative(fold, X["train"].iloc[val_idx])
                    folds.append(
                        {
                            "train_origin_end": X["train"].index[train_idx[-1]].isoformat(),
                            "validation_origin_start": X["train"].index[val_idx[0]].isoformat(),
                            "metrics": metrics(
                                y["train"][val_idx],
                                forecast,
                                mape_min_actual=self.policy.mape_min_actual,
                            ),
                        }
                    )
                pipeline = make_pipeline(algorithm, self.policy.seed, self.settings.ml_threads)
                pipeline.fit(X["train"], y["train"])
                trained[algorithm] = pipeline
                cv_results[algorithm] = folds
                comparison[algorithm] = {}
                for split in ("train", "validation"):
                    predicted, clipped = predict_nonnegative(pipeline, X[split])
                    comparison[algorithm][split] = metrics(
                        y[split], predicted, mape_min_actual=self.policy.mape_min_actual
                    ) | {"negative_raw_outputs_clipped": clipped}
                durations[algorithm] = time.perf_counter() - started
                run_rows[algorithm] = run
            except Exception:
                self.session.rollback()
                run = self.session.get(TrainingRun, run.id)
                run.status, run.finished_at = "failed", datetime.now(UTC)
                self.session.commit()
                raise
        # Freeze selection using validation only BEFORE any model test scoring.
        selected = min(ALGORITHMS, key=lambda name: comparison[name]["validation"]["mae"])
        benchmark = min(
            comparison[name]["validation"]["mae"] for name in ("persistence", "seasonal_naive")
        )
        improves = comparison[selected]["validation"]["mae"] < benchmark
        for algorithm, pipeline in trained.items():
            predicted, clipped = predict_nonnegative(pipeline, X["test"])
            raw_test[algorithm] = predicted
            comparison[algorithm]["test"] = metrics(
                y["test"], predicted, mape_min_actual=self.policy.mape_min_actual
            ) | {"negative_raw_outputs_clipped": clipped}
        root = Path(self.settings.model_artifact_root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        experiment_dir = root / f"experiment-{scope_key}"
        experiment_dir.mkdir(exist_ok=True)
        eda = describe_eda(values, target, X["train"].index)
        report = {
            "target": target,
            "horizon_hours": horizon,
            "mode": mode,
            "dataset_checksum": dataset.checksum,
            "dataset_version_id": str(dataset.id),
            "target_kind": manifest["target_kind"],
            "selected_on_validation": selected,
            "beats_best_naive_validation": improves,
            "comparison": comparison,
            "walk_forward": cv_results,
            "training_duration_seconds": durations,
            "splits": splits,
            "split_rows": {k: len(v) for k, v in positions.items()},
            "eda": eda,
            "policy": self.policy.to_dict(),
            "library_versions": versions(),
            "limitations": [
                "Retrospective modelled-target metrics do not validate measured station pollution forecasts."
            ]
            if mode == "retrospective_research"
            else [],
        }
        write_json(experiment_dir / "evaluation_report.json", report)
        pair_frame = pd.DataFrame(
            {
                "origin_at": X["test"].index,
                "target_at": X["test"].index + pd.Timedelta(horizon, unit="h"),
                "actual": y["test"],
                **raw_test,
            }
        )
        pair_frame.to_csv(experiment_dir / "heldout_predictions.csv", index=False)
        plot_experiment(
            experiment_dir,
            values,
            target,
            X["train"].index,
            pair_frame.target_at,
            y["test"],
            raw_test,
            comparison,
            f"{target} / +{horizon}h / {mode} / {manifest['target_kind']}",
            unit=quality["lineage"][target]["unit"],
        )
        created = []
        for algorithm, pipeline in trained.items():
            version = f"{scope_key}-{algorithm}"
            directory = root / version
            directory.mkdir(exist_ok=True)
            joblib.dump(pipeline, directory / "pipeline.joblib")
            if algorithm == "xgboost":
                pipeline.named_steps["regressor"].save_model(directory / "regressor.ubj")
            background = pipeline[:-1].transform(X["train"].iloc[:64])
            np.save(directory / "background.npy", background, allow_pickle=False)
            try:
                explanation = explain(pipeline, background, X["test"].iloc[:8])
            except Exception as exc:
                explanation = {
                    "status": "unavailable",
                    "reason": type(exc).__name__,
                    "limitations": [
                        "Explanation computation failed; no importance values are fabricated."
                    ],
                }
            write_json(directory / "shap_report.json", explanation)
            write_json(directory / "evaluation_report.json", report)
            pair_frame[["origin_at", "target_at", "actual", algorithm]].to_csv(
                directory / "heldout_predictions.csv", index=False
            )
            training_statistics = {
                column: {
                    "missing_fraction": float(X["train"][column].isna().mean()),
                    "quantiles": [
                        float(v)
                        for v in X["train"][column]
                        .dropna()
                        .quantile(np.linspace(0, 1, 11))
                        .unique()
                    ],
                }
                for column in X["train"]
            }
            metadata = {
                "model_version": version,
                "algorithm": algorithm,
                "dataset_checksum": dataset.checksum,
                "dataset_version_id": str(dataset.id),
                "feature_schema_version": FEATURE_SCHEMA,
                "features": list(features.columns),
                "target": target,
                "horizon_hours": horizon,
                "target_kind": manifest["target_kind"],
                "location_id": manifest["location_id"],
                "timezone": manifest["timezone"],
                "air_source": manifest["air_source"],
                "weather_source": manifest["weather_source"],
                "mode": mode,
                "target_lineage": quality["lineage"][target],
                "selected_on_validation": selected == algorithm,
                "beats_best_naive_validation": improves if selected == algorithm else False,
                "production_eligible": mode == "strict"
                and manifest["target_kind"] == "station_observation"
                and improves
                and selected == algorithm
                and self.policy.min_history_days >= 90
                and self.policy.min_holdout_days >= 14
                and self.policy.min_coverage >= 0.8
                and self.policy.min_train_days >= 30
                and self.policy.purge_hours >= 72,
                "postprocessing": "clip_nonnegative",
                "statistics": training_statistics,
                "splits": splits,
                "dataset_period_start": dataset.period_start.isoformat(),
                "dataset_period_end": dataset.period_end.isoformat(),
                "training_duration_seconds": durations[algorithm],
                "shap_status": explanation["status"],
                "policy": self.policy.to_dict(),
            }
            card = f"# {version}\n\nTarget: {target}; lead: {horizon} hours.\n\nMode: **{mode}**. Ground truth kind: **{manifest['target_kind']}**.\n\nValidation selection: {selected}. Beats best naive validation MAE: {improves}.\n\nThis model is not an official air-quality product. Retrospective modelled-target scores do not establish station-ground-truth accuracy or historical feature availability. No prediction interval is supplied. SHAP describes the regressor and does not establish physical causation.\n\nSee evaluation_report.json for actual held-out metrics, split counts, baselines, preprocessing and limitations.\n"
            (directory / "MODEL_CARD.md").write_text(card, encoding="utf-8")
            path, checksum = seal(directory, metadata, self.settings)
            model = ModelVersion(
                training_run_id=run_rows[algorithm].id,
                location_id=uuid.UUID(manifest["location_id"]),
                version=version,
                artifact_uri=str(path),
                checksum=checksum,
                target=target,
                horizon_hours=horizon,
                feature_schema_version=FEATURE_SCHEMA,
                status="validated" if metadata["production_eligible"] else "registered",
                model_details={
                    k: metadata[k]
                    for k in (
                        "algorithm",
                        "target_kind",
                        "mode",
                        "selected_on_validation",
                        "beats_best_naive_validation",
                        "production_eligible",
                        "target_lineage",
                        "shap_status",
                    )
                },
            )
            self.session.add(model)
            self.session.flush()
            for split in ("train", "validation", "test"):
                scores = comparison[algorithm][split]
                for metric in ("mae", "rmse", "r2", "mape"):
                    value = scores[metric]
                    self.session.add(
                        ModelEvaluationMetric(
                            model_version_id=model.id,
                            location_id=model.location_id,
                            split=split,
                            horizon_hours=horizon,
                            metric=metric,
                            value=value,
                            undefined_reason=scores.get(metric + "_undefined_reason")
                            if value is None
                            else None,
                            n_samples=scores["mape_n_samples"]
                            if metric == "mape"
                            else scores["n_samples"],
                            unit="%"
                            if metric == "mape"
                            else "dimensionless"
                            if metric == "r2"
                            else quality["lineage"][target]["unit"],
                        )
                    )
            run = run_rows[algorithm]
            run.status, run.finished_at = "succeeded", datetime.now(UTC)
            run.environment_uri = str(directory / "manifest.json")
            self.session.commit()
            created.append(
                {
                    "version": version,
                    "algorithm": algorithm,
                    "selected": selected == algorithm,
                    "metrics": comparison[algorithm],
                    "shap_status": explanation["status"],
                }
            )
        return {
            "target": target,
            "horizon_hours": horizon,
            "status": "trained",
            "selected": selected,
            "beats_best_naive_validation": improves,
            "report_path": str(experiment_dir / "evaluation_report.json"),
            "models": created,
        }
