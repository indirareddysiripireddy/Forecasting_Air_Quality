from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.api.v1.routes import envelope, list_response, pager
from app.core.errors import APIError
from app.core.security import current_user, require_admin
from app.database.session import get_session
from app.models import (
    AlertEvent,
    AlertRule,
    DataSource,
    IngestionRun,
    Job,
    Location,
    NotificationDelivery,
    SystemAuditLog,
    User,
    UserPreference,
)
from app.schemas import AlertRead, AuditRead, Envelope, PageQuery, UserPreferenceRead, UserRead
from app.schemas.integration import (
    AlertEventRead,
    AlertHistoryQuery,
    AlertWrite,
    EvaluationBatch,
    PreferenceUpdate,
    ProfileUpdate,
    PublicJobRead,
    RefreshBatch,
    SystemStatus,
)
from app.services.alerts import audit, evaluate_owned, owned_rule, write_rule

router = APIRouter(tags=["application integration"])


@router.get("/users/me/preferences", response_model=Envelope[UserPreferenceRead])
def preferences(request: Request, user=Depends(current_user), session=Depends(get_session)):
    row = session.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if not row:
        session.execute(
            insert(UserPreference)
            .values(user_id=user.id, theme="system", timezone="Asia/Kolkata")
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        session.commit()
        row = session.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    return envelope(request, UserPreferenceRead.model_validate(row))


@router.patch("/users/me/preferences", response_model=Envelope[UserPreferenceRead])
def save_preferences(
    request: Request,
    payload: PreferenceUpdate,
    user=Depends(current_user),
    session=Depends(get_session),
):
    if payload.default_location_id and not session.get(Location, payload.default_location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Default location does not exist")
    values = payload.model_dump()
    session.execute(
        insert(UserPreference)
        .values(user_id=user.id, **values)
        .on_conflict_do_update(
            index_elements=["user_id"], set_={**values, "updated_at": datetime.now(UTC)}
        )
    )
    audit(session, user.id, "preferences.update", "user", user.id, request.state.request_id)
    session.commit()
    return envelope(
        request,
        UserPreferenceRead.model_validate(
            session.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
        ),
    )


@router.patch("/users/me", response_model=Envelope[UserRead])
def update_profile(
    request: Request,
    payload: ProfileUpdate,
    user=Depends(current_user),
    session=Depends(get_session),
):
    user.display_name = payload.display_name.strip() if payload.display_name else None
    audit(session, user.id, "profile.update", "user", user.id, request.state.request_id)
    session.commit()
    return envelope(request, UserRead.model_validate(user))


@router.post("/alerts", response_model=Envelope[AlertRead], status_code=201)
def create_alert(
    request: Request,
    payload: AlertWrite,
    response: Response,
    user=Depends(current_user),
    session=Depends(get_session),
):
    session.scalar(select(User).where(User.id == user.id).with_for_update())
    row = write_rule(session, user, payload, request.state.request_id)
    response.headers["Location"] = f"/api/v1/alerts/{row.id}"
    return envelope(request, AlertRead.model_validate(row))


@router.patch("/alerts/{rule_id}", response_model=Envelope[AlertRead])
def update_alert(
    request: Request,
    rule_id: UUID,
    payload: AlertWrite,
    user=Depends(current_user),
    session=Depends(get_session),
):
    row = owned_rule(session, user.id, rule_id)
    return envelope(
        request,
        AlertRead.model_validate(write_rule(session, user, payload, request.state.request_id, row)),
    )


@router.delete("/alerts/{rule_id}", status_code=204)
def delete_alert(
    request: Request, rule_id: UUID, user=Depends(current_user), session=Depends(get_session)
):
    row = owned_rule(session, user.id, rule_id)
    row.enabled, row.deleted_at = False, datetime.now(UTC)
    audit(session, user.id, "alert.delete", "alert_rule", row.id, request.state.request_id)
    session.commit()
    return Response(status_code=204)


@router.post("/alerts/evaluate", response_model=Envelope[EvaluationBatch])
def evaluate(request: Request, user=Depends(current_user), session=Depends(get_session)):
    if not request.app.state.limiter.allowed(
        (str(user.id), "alert-evaluation"), 6, __import__("time").monotonic()
    ):
        raise APIError(429, "RATE_LIMITED", "Wait before evaluating alerts again")
    if request.app.state.settings.serverless_on_demand:
        from app.services.on_demand import refresh_estimates

        locations = session.scalars(
            select(AlertRule.location_id)
            .where(
                AlertRule.user_id == user.id,
                AlertRule.enabled.is_(True),
                AlertRule.deleted_at.is_(None),
            )
            .distinct()
            .limit(3)
        ).all()
        for location_id in locations:
            refresh_estimates(request, location_id)
    return envelope(request, evaluate_owned(session, user.id))


@router.get("/alerts/history", response_model=Envelope[list[AlertEventRead]])
def alert_history(
    request: Request,
    query: Annotated[AlertHistoryQuery, Query()],
    user=Depends(current_user),
    session=Depends(get_session),
):
    stmt = select(AlertEvent).join(AlertRule).where(AlertRule.user_id == user.id)
    if query.rule_id:
        stmt = stmt.where(AlertEvent.rule_id == query.rule_id)
    rows, cursor = pager(request).page(
        session,
        stmt,
        AlertEvent,
        query,
        f"alert-history:{user.id}:{query.rule_id}",
        AlertEvent.triggered_at,
    )
    deliveries = (
        dict(
            session.execute(
                select(NotificationDelivery.alert_event_id, NotificationDelivery.status).where(
                    NotificationDelivery.alert_event_id.in_([r.id for r in rows]),
                    NotificationDelivery.channel == "in_app",
                )
            ).all()
        )
        if rows
        else {}
    )
    data = [
        AlertEventRead(
            id=r.id,
            rule_id=r.rule_id,
            triggered_at=r.triggered_at,
            evidence=r.evidence,
            delivery_status=deliveries.get(r.id),
        )
        for r in rows
    ]
    return envelope(request, data, status="available" if data else "empty", cursor=cursor)


@router.get("/admin/system-status", response_model=Envelope[SystemStatus])
def system_status(request: Request, user=Depends(require_admin), session=Depends(get_session)):
    counts = dict(session.execute(select(Job.status, func.count()).group_by(Job.status)).all())
    return envelope(
        request,
        SystemStatus(
            database="reachable",
            queued_jobs=counts.get("queued", 0),
            running_jobs=counts.get("running", 0),
            failed_jobs=counts.get("dead_letter", 0),
            checked_at=datetime.now(UTC),
        ),
    )


@router.get("/admin/audit", response_model=Envelope[list[AuditRead]])
def audit_history(
    request: Request,
    query: Annotated[PageQuery, Query()],
    user=Depends(require_admin),
    session=Depends(get_session),
):
    return list_response(
        request, session, select(SystemAuditLog), SystemAuditLog, query, AuditRead, "admin-audit"
    )


@router.post(
    "/locations/{location_id}/refresh", response_model=Envelope[RefreshBatch], status_code=202
)
def refresh_location(request: Request, location_id: UUID, session=Depends(get_session)):
    """Bounded public estimates refresh; provider I/O belongs to the durable worker."""
    if not session.get(Location, location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Location does not exist")
    peer = request.client.host if request.client else "unknown"
    if not request.app.state.limiter.allowed(
        (peer, "public-refresh"), 5, __import__("time").monotonic()
    ):
        raise APIError(
            429, "RATE_LIMITED", "Location refresh is limited to five requests per minute"
        )
    now = datetime.now(UTC)
    if request.app.state.settings.serverless_on_demand:
        from app.services.on_demand import refresh_estimates

        refresh_estimates(request, location_id)
        return envelope(
            request,
            RefreshBatch(
                location_id=location_id,
                jobs=[],
                reused_recent_data=True,
                providers=["open_meteo_air_quality", "open_meteo_weather"],
            ),
        )
    jobs, providers = [], ["open_meteo_air_quality", "open_meteo_weather"]
    for provider in providers:
        recent = session.scalar(
            select(IngestionRun.id)
            .join(DataSource)
            .where(
                DataSource.code == provider,
                IngestionRun.location_id == location_id,
                IngestionRun.status.in_(["succeeded", "partial"]),
                IngestionRun.finished_at >= now - timedelta(minutes=10),
            )
            .limit(1)
        )
        if recent:
            continue
        key = f"public-refresh:{location_id}:{provider}:{int(now.timestamp()) // 300}"
        session.execute(
            insert(Job)
            .values(
                kind="environment_ingestion",
                status="queued",
                run_after=now,
                idempotency_key=key,
                payload={
                    "location_id": str(location_id),
                    "provider": provider,
                    "past_days": 1,
                    "forecast_hours": 72,
                },
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
        )
        jobs.append(session.scalar(select(Job.id).where(Job.idempotency_key == key)))
    session.commit()
    return envelope(
        request,
        RefreshBatch(
            location_id=location_id, jobs=jobs, reused_recent_data=not jobs, providers=providers
        ),
    )


@router.get("/locations/{location_id}/refresh-status", response_model=Envelope[list[PublicJobRead]])
def refresh_status(
    request: Request,
    location_id: UUID,
    ids: Annotated[list[UUID], Query(min_length=1, max_length=2)],
    session=Depends(get_session),
):
    rows = session.scalars(
        select(Job).where(Job.id.in_(ids), Job.kind == "environment_ingestion")
    ).all()
    if len(rows) != len(set(ids)) or any(
        r.payload.get("location_id") != str(location_id)
        or r.payload.get("provider") not in {"open_meteo_air_quality", "open_meteo_weather"}
        for r in rows
    ):
        raise APIError(404, "JOB_NOT_FOUND", "Refresh jobs do not belong to this location")
    return envelope(request, [PublicJobRead.model_validate(r) for r in rows])
