import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import select

from app.ml.artifacts import load_artifact, write_json
from app.ml.datasets import load_dataset
from app.ml.evaluation import split_chronologically
from app.ml.features import build_features
from app.ml.plots import plot_experiment
from app.ml.policy import MLUnavailable, TrainingPolicy
from app.models import DatasetVersion, ModelVersion


def export_evaluation_report(session, settings, output):
    models = list(session.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())))
    if not models:
        raise MLUnavailable("NO_TRAINED_MODELS", "No trained models exist to report")
    latest = {}
    cohort = (models[0].training_run.dataset_version_id, models[0].model_details.get("mode"))
    trials = {}
    for model in models:
        if (model.training_run.dataset_version_id, model.model_details.get("mode")) != cohort:
            continue
        trials.setdefault(model.version.split("-")[0], []).append(model)
    selected_scopes = set()
    for trial in trials.values():
        if {m.model_details.get("algorithm") for m in trial} != {
            "linear_regression",
            "random_forest",
            "xgboost",
        }:
            continue
        scope = (trial[0].target, trial[0].horizon_hours)
        if scope in selected_scopes:
            continue
        selected_scopes.add(scope)
        for model in trial:
            latest[(model.target, model.horizon_hours, model.model_details["algorithm"])] = model
    if not latest:
        raise MLUnavailable(
            "NO_COMPLETE_COMPARISON_COHORT",
            "No complete algorithm comparison exists for the latest dataset/evaluation mode",
        )
    rows = []
    groups = {}
    manifests = {}
    for key, model in latest.items():
        _, manifest, directory = load_artifact(model, settings)
        report = json.loads((directory / "evaluation_report.json").read_text(encoding="utf-8"))
        metrics = report["comparison"][manifest["algorithm"]]
        row = {
            "target": model.target,
            "horizon_hours": model.horizon_hours,
            "algorithm": manifest["algorithm"],
            "model_version": model.version,
            "dataset_version_id": manifest["dataset_version_id"],
            "target_kind": manifest["target_kind"],
            "evaluation_mode": manifest["mode"],
            "selected_on_validation": manifest["selected_on_validation"],
            "validation_mae": metrics["validation"]["mae"],
            "test_mae": metrics["test"]["mae"],
            "test_rmse": metrics["test"]["rmse"],
            "test_r2": metrics["test"]["r2"],
            "test_mape": metrics["test"]["mape"],
            "test_n": metrics["test"]["n_samples"],
            "mape_n": metrics["test"]["mape_n_samples"],
            "mape_excluded": metrics["test"]["mape_excluded_count"],
            "unit": manifest["target_lineage"]["unit"],
            "training_duration_seconds": manifest["training_duration_seconds"],
            "shap_status": manifest["shap_status"],
        }
        rows.append(row)
        groups[(model.target, model.horizon_hours)] = report
        manifests[(model.target, model.horizon_hours)] = manifest
    rows.sort(key=lambda r: (r["target"], r["horizon_hours"], r["algorithm"]))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "registered_model_count": len(models),
        "latest_scope_model_count": len(rows),
        "scope_count": len(groups),
        "comparison_cohort": {"dataset_version_id": str(cohort[0]), "evaluation_mode": cohort[1]},
        "active_operational_models": sum(m.status == "active" for m in models),
        "metrics": rows,
        "scope_reports": [
            {"target": t, "horizon_hours": h, "report": r} for (t, h), r in sorted(groups.items())
        ],
        "limitations": [
            "These actual experiments use real modelled-history targets, not measured station ground truth.",
            "Historical publication availability is not verified; default operational predictions remain unavailable.",
            "Models are selected on validation only; negative R² and baseline failures are retained.",
            "Six evaluated lead hours are not a continuous hourly forecast; no intermediate points are invented.",
        ],
    }
    write_json(output / "evaluation_summary.json", summary)
    with (output / "model_metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Phase 4 actual research evaluation",
        "",
        "**Real trained models against Open-Meteo/CAMS modelled concentrations. These are not station-ground-truth accuracy scores.**",
        "",
        f"Registered model versions: {len(models)}. Latest comparable scope models: {len(rows)} across {len(groups)} target/lead scopes. Active operational models: {summary['active_operational_models']}.",
        "",
        "The three initial verification models are preserved alongside the full experiment. Default operational inference remains unavailable. Research inference requires explicit experimental opt-in.",
        "",
        "## Validation-selected models",
        "",
        "MAE values are in the pollutant concentration unit. The baseline below is also selected by validation, never by its test score.",
        "",
        "| Target | Lead (h) | Validation-selected model | Validation MAE | Test MAE | Selected naive baseline test MAE | Test R² | Beats naive on validation |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for (target, horizon), report in sorted(groups.items()):
        selected = report["selected_on_validation"]
        chosen = report["comparison"][selected]
        baseline = min(
            ("persistence", "seasonal_naive"),
            key=lambda name: report["comparison"][name]["validation"]["mae"],
        )
        r2 = chosen["test"]["r2"]
        lines.append(
            f"| {target} | {horizon} | {selected} | {chosen['validation']['mae']:.3f} | {chosen['test']['mae']:.3f} | {report['comparison'][baseline]['test']['mae']:.3f} | {r2:.3f} | {report['beats_best_naive_validation']} |"
            if r2 is not None
            else f"| {target} | {horizon} | {selected} | {chosen['validation']['mae']:.3f} | {chosen['test']['mae']:.3f} | {report['comparison'][baseline]['test']['mae']:.3f} | undefined | {report['beats_best_naive_validation']} |"
        )
    lines += [
        "",
        "## Evidence and limitations",
        "",
        "See [all model metrics](model_metrics.csv) and [complete reports](evaluation_summary.json) for actual fold/split counts, naive baselines, MAE/RMSE/R², valid MAPE subsets, missingness, outlier analysis, training times and versions. No test score was used to change the selected algorithm.",
        "",
        "Training-only preprocessing, causal lags/shifted rolling windows and 72-hour purge gaps are enforced. Each validation/test label span is at least 14 days. Research mode uses past valid-time values but cannot establish historical provider publication/revision availability. Weather missing values are imputed from training-only statistics; target labels are never imputed.",
        "",
        "This roughly three-month, one-location modelled-data study does not establish annual/seasonal generalization or measured air-pollution forecasting skill. The default API has no eligible active operational model. CPCB AQI is withheld for these instantaneous grid targets; confidence intervals and individual health risk are not claimed.",
        "",
        "## Representative actual PM2.5 +24h figures",
        "",
        "![Training EDA](training_eda.png)",
        "",
        "![Training correlations](training_correlations.png)",
        "",
        "![Held-out predictions](heldout_predictions.png)",
        "",
        "![Validation model comparison](model_comparison.png)",
        "",
    ]
    representative = ("pm25", 24) if ("pm25", 24) in groups else next(iter(groups))
    report = groups[representative]
    manifest = manifests[representative]
    dataset = session.get(DatasetVersion, manifest["dataset_version_id"])
    (values, available, _), _ = load_dataset(dataset, settings)
    features, labels, eligible = build_features(
        values,
        available,
        manifest["target"],
        manifest["horizon_hours"],
        manifest["timezone"],
        mode="retrospective" if manifest["mode"] == "retrospective_research" else "strict",
    )
    parts, _ = split_chronologically(
        features, labels, eligible, TrainingPolicy(**manifest["policy"])
    )
    selected_model = latest[
        (representative[0], representative[1], report["selected_on_validation"])
    ]
    experiment = Path(settings.model_artifact_root) / (
        "experiment-" + selected_model.version.split("-")[0]
    )
    heldout = pd.read_csv(experiment / "heldout_predictions.csv")
    plot_experiment(
        output,
        values,
        manifest["target"],
        features.index[parts["train"]],
        pd.to_datetime(heldout.target_at, utc=True),
        heldout.actual.to_numpy(),
        {
            name: heldout[name].to_numpy()
            for name in ("linear_regression", "random_forest", "xgboost")
        },
        report["comparison"],
        f"{manifest['target']} / +{manifest['horizon_hours']}h / retrospective research / modelled target",
        unit=manifest["target_lineage"]["unit"],
    )
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return {
        "status": "available",
        "report": str(output / "README.md"),
        "models": len(rows),
        "registered_versions": len(models),
    }
