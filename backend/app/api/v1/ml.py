import json
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.v1.routes import envelope, pager
from app.core.errors import APIError
from app.core.security import require_admin
from app.database.session import get_session
from app.ml.artifacts import load_artifact
from app.ml.explain import explain
from app.ml.policy import MLUnavailable
from app.ml.prediction import PredictionService
from app.models import (
    DatasetVersion,
    ForecastRecord,
    ForecastRun,
    Job,
    ModelEvaluationMetric,
    ModelMonitoringRun,
    ModelVersion,
    SystemAuditLog,
    TrainingRun,
)
from app.schemas import Envelope, ErrorEnvelope, PageQuery
from app.schemas.environment import JobRead
from app.schemas.integration import TrainingRunRead
from app.schemas.ml import (
    BacktestQuery,
    BacktestRead,
    EvaluationRead,
    MetricsQuery,
    MLForecastQuery,
    ModelStatusRequest,
    PredictionBatchRead,
    PredictionRead,
    PredictionRequest,
    TrainingRequest,
)

router = APIRouter(
    tags=["machine learning"],
    responses={
        status: {"model": ErrorEnvelope} for status in (400, 401, 403, 404, 409, 422, 429, 500, 503)
    },
)


def model_by_version(session, version):
    model = session.scalar(select(ModelVersion).where(ModelVersion.version == version))
    if not model:
        raise APIError(404, "MODEL_NOT_FOUND", "Model version does not exist")
    return model


@router.get("/forecast/model", response_model=Envelope[PredictionRead | None])
def model_forecast(
    request: Request, query: Annotated[MLForecastQuery, Query()], session=Depends(get_session)
):
    try:
        data = PredictionService(session, request.app.state.settings).predict(
            query.location_id,
            query.pollutant,
            query.horizon_hours,
            experimental=query.experimental,
            model_version=query.model_version,
        )
    except MLUnavailable as exc:
        if exc.code.startswith("ARTIFACT") or exc.code in {
            "MODEL_LOAD_FAILURE",
            "NONFINITE_MODEL_OUTPUT",
            "FEATURE_SCHEMA_MISMATCH",
        }:
            raise
        if exc.code == "LOCATION_NOT_FOUND":
            raise APIError(404, exc.code, exc.message) from None
        return envelope(request, None, status="unavailable", warnings=[exc.code])
    return envelope(
        request,
        data,
        warnings=["EXPERIMENTAL_PREDICTIONS_REQUESTED"] if data["experimental"] else [],
    )


@router.post("/predictions", response_model=Envelope[PredictionBatchRead])
def predictions(request: Request, payload: PredictionRequest, session=Depends(get_session)):
    service = PredictionService(session, request.app.state.settings)
    now = datetime.now(UTC)
    results = []
    missing = []
    for target in dict.fromkeys(payload.targets):
        for horizon in payload.horizons:
            try:
                results.append(
                    service.predict(
                        payload.location_id,
                        target,
                        horizon,
                        experimental=payload.experimental,
                        now=now,
                    )
                )
            except MLUnavailable as exc:
                if exc.code.startswith("ARTIFACT") or exc.code in {
                    "MODEL_LOAD_FAILURE",
                    "NONFINITE_MODEL_OUTPUT",
                    "FEATURE_SCHEMA_MISMATCH",
                }:
                    raise
                missing.append(
                    {
                        "target": target,
                        "horizon_hours": horizon,
                        "status": "unavailable",
                        "error_code": exc.code,
                        "reason": exc.message,
                    }
                )
    return envelope(
        request,
        {
            "predictions": results,
            "unavailable": missing,
            "aqi": service.aqi_for_batch(results),
            "resolution": "evaluated_lead_hours_only",
        },
        status="unavailable" if not results else "partial" if missing else "available",
        warnings=["EXPERIMENTAL_PREDICTIONS_REQUESTED"] if payload.experimental else [],
    )


@router.get("/models/metrics", response_model=Envelope[list[EvaluationRead]])
def model_metrics(
    request: Request, query: Annotated[MetricsQuery, Query()], session=Depends(get_session)
):
    stmt = (
        select(ModelEvaluationMetric)
        .join(ModelVersion, ModelVersion.id == ModelEvaluationMetric.model_version_id)
        .where(ModelEvaluationMetric.split == query.split)
    )
    for condition in (
        ModelVersion.version == query.model_version if query.model_version else None,
        ModelVersion.target == query.target if query.target else None,
        ModelVersion.horizon_hours == query.horizon_hours if query.horizon_hours else None,
        ModelVersion.training_run_id.in_(
            select(TrainingRun.id).where(TrainingRun.dataset_version_id == query.dataset_version_id)
        )
        if query.dataset_version_id
        else None,
    ):
        if condition is not None:
            stmt = stmt.where(condition)
    scope = "model-metrics:" + query.model_dump_json(exclude={"limit", "cursor"})
    rows, cursor = pager(request).page(session, stmt, ModelEvaluationMetric, query, scope)
    data = []
    for row in rows:
        model = session.get(ModelVersion, row.model_version_id)
        data.append(
            EvaluationRead(
                id=row.id,
                model_version=model.version,
                dataset_version_id=model.training_run.dataset_version_id,
                target=model.target,
                target_kind=model.model_details.get("target_kind"),
                evaluation_mode=model.model_details.get("mode"),
                split=row.split,
                horizon_hours=row.horizon_hours,
                metric=row.metric,
                value=row.value,
                undefined_reason=row.undefined_reason,
                n_samples=row.n_samples,
                unit=row.unit,
            )
        )
    return envelope(request, data, cursor=cursor, status="available" if data else "empty")


@router.get("/models/{version}/report", response_model=Envelope[dict])
def report(request: Request, version: str, session=Depends(get_session)):
    _, _, directory = load_artifact(model_by_version(session, version), request.app.state.settings)
    return envelope(
        request, json.loads((directory / "evaluation_report.json").read_text(encoding="utf-8"))
    )


@router.get("/models/{version}/predictions", response_model=Envelope[BacktestRead])
def heldout(
    request: Request,
    version: str,
    query: Annotated[BacktestQuery, Query()],
    session=Depends(get_session),
):
    _, manifest, directory = load_artifact(
        model_by_version(session, version), request.app.state.settings
    )
    frame = pd.read_csv(directory / "heldout_predictions.csv")
    subset = frame.iloc[query.offset : query.offset + query.limit]
    return envelope(
        request,
        {
            "kind": "heldout_backtest",
            "model_version": version,
            "target_kind": manifest["target_kind"],
            "mode": manifest["mode"],
            "points": subset.to_dict("records"),
            "next_offset": query.offset + len(subset)
            if query.offset + len(subset) < len(frame)
            else None,
        },
    )


@router.get("/models/{version}/explanations", response_model=Envelope[dict])
def explanation(
    request: Request,
    version: str,
    forecast_record_id: UUID | None = None,
    session=Depends(get_session),
):
    model = model_by_version(session, version)
    pipeline, manifest, directory = load_artifact(model, request.app.state.settings)
    if not forecast_record_id:
        return envelope(
            request,
            {
                "scope": "heldout_backtest",
                **json.loads((directory / "shap_report.json").read_text(encoding="utf-8")),
            },
        )
    point = session.get(ForecastRecord, forecast_record_id)
    run = session.get(ForecastRun, point.run_id) if point else None
    if not run or run.model_version_id != model.id:
        raise APIError(404, "PREDICTION_NOT_FOUND", "Prediction does not belong to this model")
    frame = pd.DataFrame([run.source_metadata["features"]], columns=manifest["features"]).astype(
        float
    )
    try:
        result = explain(pipeline, np.load(directory / "background.npy", allow_pickle=False), frame)
    except Exception:
        return envelope(
            request,
            {"status": "unavailable", "reason": "SHAP_COMPUTATION_UNAVAILABLE"},
            status="unavailable",
        )
    return envelope(
        request, {"scope": "saved_ml_prediction", "forecast_record_id": str(point.id), **result}
    )


@router.get("/models/{version}/monitoring", response_model=Envelope[dict | None])
def monitoring(request: Request, version: str, session=Depends(get_session)):
    model = model_by_version(session, version)
    latest = session.scalar(
        select(ModelMonitoringRun)
        .where(ModelMonitoringRun.model_version_id == model.id)
        .order_by(ModelMonitoringRun.evaluated_at.desc())
        .limit(1)
    )
    return envelope(
        request,
        latest.summary if latest else None,
        status="available" if latest else "unavailable",
        warnings=[] if latest else ["NO_MONITORING_RUN"],
    )


@router.post("/admin/training-jobs", response_model=Envelope[JobRead], status_code=202)
def training_job(
    request: Request,
    payload: TrainingRequest,
    idempotency_key: Annotated[str, Header(min_length=1, max_length=200)],
    admin=Depends(require_admin),
    session=Depends(get_session),
):
    if not session.get(DatasetVersion, payload.dataset_version_id):
        raise APIError(404, "DATASET_NOT_FOUND", "Dataset version does not exist")
    body = payload.model_dump(mode="json")
    key = f"training:{admin.id}:{idempotency_key}"
    session.execute(
        insert(Job)
        .values(
            kind="ml_training",
            payload=body,
            idempotency_key=key,
            status="queued",
            run_after=datetime.now(UTC),
        )
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
    )
    job = session.scalar(select(Job).where(Job.idempotency_key == key))
    if job.payload != body:
        raise APIError(409, "IDEMPOTENCY_CONFLICT", "Key was used for a different training request")
    session.add(
        SystemAuditLog(
            actor_id=admin.id,
            action="model.training.enqueue",
            resource_type="job",
            resource_id=job.id,
            request_id=request.state.request_id,
            occurred_at=datetime.now(UTC),
            redacted_details={"mode": payload.mode},
        )
    )
    session.commit()
    return envelope(request, JobRead.model_validate(job))


@router.get("/admin/training-runs", response_model=Envelope[list[TrainingRunRead]])
def training_runs(
    request: Request,
    query: Annotated[PageQuery, Query()],
    admin=Depends(require_admin),
    session=Depends(get_session),
):
    rows, cursor = pager(request).page(
        session, select(TrainingRun), TrainingRun, query, "training-runs"
    )
    return envelope(
        request,
        [
            {
                "id": str(r.id),
                "algorithm": r.algorithm,
                "status": r.status,
                "dataset_version_id": str(r.dataset_version_id),
                "started_at": r.started_at,
                "finished_at": r.finished_at,
            }
            for r in rows
        ],
        cursor=cursor,
    )


@router.patch("/admin/models/{version}", response_model=Envelope[dict])
def model_status(
    request: Request,
    version: str,
    payload: ModelStatusRequest,
    admin=Depends(require_admin),
    session=Depends(get_session),
):
    model = model_by_version(session, version)
    if payload.status == "active":
        _, manifest, _ = load_artifact(model, request.app.state.settings)
        if (
            not manifest["production_eligible"]
            or manifest["mode"] != "strict"
            or manifest["target_kind"] != "station_observation"
        ):
            raise APIError(
                409,
                "RESEARCH_MODEL_CANNOT_BE_PROMOTED",
                "Operational promotion requires strict station-target validation and benchmark improvement",
            )
        previous = session.scalars(
            select(ModelVersion)
            .where(
                ModelVersion.location_id == model.location_id,
                ModelVersion.target == model.target,
                ModelVersion.horizon_hours == model.horizon_hours,
                ModelVersion.status == "active",
            )
            .with_for_update()
        ).all()
        for old in previous:
            old.status = "retired"
        session.flush()
        model.promoted_by = admin.id
    model.status = payload.status
    session.add(
        SystemAuditLog(
            actor_id=admin.id,
            action="model.status.change",
            resource_type="model",
            resource_id=model.id,
            request_id=request.state.request_id,
            occurred_at=datetime.now(UTC),
            redacted_details={"version": version, "status": payload.status},
        )
    )
    session.commit()
    return envelope(request, {"model_version": version, "status": model.status})
