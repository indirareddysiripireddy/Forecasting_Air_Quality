from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import select, text

from app.core.errors import APIError
from app.core.security import csrf_check, current_user, issue_session, locked_refresh
from app.database.session import get_session
from app.models import AlertRule, Location, ModelVersion, MonitoringStation, User
from app.repositories.read import ReadRepository
from app.schemas import (
    AlertRead,
    CurrentQuery,
    CurrentRead,
    Envelope,
    ErrorEnvelope,
    HealthRead,
    HistoryQuery,
    LocationQuery,
    LocationRead,
    LoginRequest,
    MeasurementRead,
    ModelQuery,
    ModelRead,
    PageQuery,
    RegisterRequest,
    StationQuery,
    StationRead,
    TokenRead,
    UserRead,
)
from app.services.air_quality import AirQualityService
from app.services.auth import AuthService
from app.services.pagination import CursorPager

router = APIRouter(
    responses={
        status: {"model": ErrorEnvelope} for status in (400, 401, 403, 404, 409, 422, 429, 500, 503)
    }
)


def envelope(request, data, *, status="available", cursor=None, warnings=None):
    return {
        "data": data,
        "meta": {
            "request_id": request.state.request_id,
            "generated_at": datetime.now(UTC),
            "status": status,
            "next_cursor": cursor,
            "warnings": warnings or [],
        },
    }


def pager(request):
    return CursorPager(request.app.state.settings.jwt_signing_secret.get_secret_value())


def list_response(request, session, stmt, model, query, schema, scope):
    rows, cursor = pager(request).page(session, stmt, model, query, scope)
    data = [schema.model_validate(row) for row in rows]
    return envelope(request, data, status="available" if data else "empty", cursor=cursor)


@router.get("/health", response_model=Envelope[HealthRead], tags=["health"])
def health(request: Request):
    return envelope(request, {"status": "alive"})


@router.get("/health/ready", response_model=Envelope[HealthRead], tags=["health"])
def ready(request: Request, session=Depends(get_session)):
    session.execute(text("SELECT 1"))
    return envelope(request, {"status": "ready", "database": "reachable"})


@router.get(
    "/air-quality/locations", response_model=Envelope[list[LocationRead]], tags=["air quality"]
)
def locations(
    request: Request, query: Annotated[LocationQuery, Query()], session=Depends(get_session)
):
    scope = "locations:" + query.model_dump_json(exclude={"cursor", "limit"})
    return list_response(
        request,
        session,
        ReadRepository(session).locations(query),
        Location,
        query,
        LocationRead,
        scope,
    )


@router.get(
    "/air-quality/stations", response_model=Envelope[list[StationRead]], tags=["air quality"]
)
def stations(
    request: Request, query: Annotated[StationQuery, Query()], session=Depends(get_session)
):
    repo = ReadRepository(session)
    if not repo.location(query.location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Location does not exist")
    scope = "stations:" + query.model_dump_json(exclude={"cursor", "limit"})
    return list_response(
        request, session, repo.stations(query), MonitoringStation, query, StationRead, scope
    )


@router.get("/air-quality/current", response_model=Envelope[CurrentRead], tags=["air quality"])
def current(
    request: Request, query: Annotated[CurrentQuery, Query()], session=Depends(get_session)
):
    if request.app.state.settings.serverless_on_demand and query.source_kind == "modelled_estimate":
        from app.services.on_demand import refresh_estimates

        if not session.get(Location, query.location_id):
            raise APIError(404, "LOCATION_NOT_FOUND", "Location does not exist")
        refresh_estimates(request, query.location_id)
    data, status, warnings = AirQualityService(session, pager(request)).current(query)
    return envelope(request, data, status=status, warnings=warnings)


@router.get(
    "/air-quality/history", response_model=Envelope[list[MeasurementRead]], tags=["air quality"]
)
def history(
    request: Request, query: Annotated[HistoryQuery, Query()], session=Depends(get_session)
):
    data, cursor = AirQualityService(session, pager(request)).history(query)
    return envelope(request, data, status="available" if data else "empty", cursor=cursor)


@router.get("/models", response_model=Envelope[list[ModelRead]], tags=["models"])
def models(request: Request, query: Annotated[ModelQuery, Query()], session=Depends(get_session)):
    scope = "models:" + query.model_dump_json(exclude={"cursor", "limit"})
    rows, cursor = pager(request).page(
        session, ReadRepository(session).models(query), ModelVersion, query, scope
    )
    data = [
        ModelRead(
            id=row.id,
            version=row.version,
            training_run_id=row.training_run_id,
            location_id=row.location_id,
            target=row.target,
            horizon_hours=row.horizon_hours,
            feature_schema_version=row.feature_schema_version,
            status=row.status,
            dataset_version_id=row.training_run.dataset_version_id,
            algorithm=row.training_run.algorithm,
            training_started_at=row.training_run.started_at,
            training_finished_at=row.training_run.finished_at,
            training_target_kind=row.model_details.get("target_kind"),
            evaluation_mode=row.model_details.get("mode"),
            production_eligible=row.model_details.get("production_eligible", False),
            selected_on_validation=row.model_details.get("selected_on_validation", False),
        )
        for row in rows
    ]
    return envelope(request, data, status="available" if data else "empty", cursor=cursor)


@router.get("/alerts", response_model=Envelope[list[AlertRead]], tags=["alerts"])
def alerts(
    request: Request,
    query: Annotated[PageQuery, Query()],
    user=Depends(current_user),
    session=Depends(get_session),
):
    return list_response(
        request,
        session,
        ReadRepository(session).alerts(user.id),
        AlertRule,
        query,
        AlertRead,
        "alerts:" + str(user.id),
    )


@router.post("/auth/register", status_code=201, response_model=Envelope[UserRead], tags=["auth"])
def register(
    request: Request, payload: RegisterRequest, response: Response, session=Depends(get_session)
):
    user = AuthService(session, request.app.state.settings).register(
        payload, request.state.request_id
    )
    response.headers["Location"] = "/api/v1/users/me"
    response.headers["Cache-Control"] = "no-store"
    return envelope(request, UserRead.model_validate(user))


def set_refresh(response, token, settings):
    response.set_cookie(
        "aerosense_refresh",
        token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="strict",
        path="/api/v1/auth",
    )
    response.headers["Cache-Control"] = "no-store"


@router.post("/auth/login", response_model=Envelope[TokenRead], tags=["auth"])
def login(
    request: Request, payload: LoginRequest, response: Response, session=Depends(get_session)
):
    tokens, refresh = AuthService(session, request.app.state.settings).login(
        payload, request.state.request_id
    )
    set_refresh(response, refresh, request.app.state.settings)
    return envelope(request, tokens)


@router.post("/auth/refresh", response_model=Envelope[TokenRead], tags=["auth"])
def refresh(request: Request, response: Response, session=Depends(get_session)):
    csrf_check(request)
    row = locked_refresh(session, request.cookies.get("aerosense_refresh"))
    user = session.get(User, row.user_id)
    if not user or not user.active:
        raise APIError(401, "UNAUTHORIZED", "Refresh session is invalid")
    row.revoked_at = datetime.now(UTC)
    tokens, token = issue_session(session, user, request.app.state.settings, row.family_id)
    session.commit()
    set_refresh(response, token, request.app.state.settings)
    return envelope(request, tokens)


@router.post("/auth/logout", status_code=204, tags=["auth"])
def logout(request: Request, session=Depends(get_session)):
    csrf_check(request)
    token = request.cookies.get("aerosense_refresh")
    if token:
        row = locked_refresh(session, token)
        from app.models import AuthSession

        for related in session.scalars(
            select(AuthSession).where(AuthSession.family_id == row.family_id)
        ):
            related.revoked_at = datetime.now(UTC)
        session.commit()
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        "aerosense_refresh",
        path="/api/v1/auth",
        secure=request.app.state.settings.app_env == "production",
        httponly=True,
        samesite="strict",
    )
    return response


@router.get("/users/me", response_model=Envelope[UserRead], tags=["auth"])
def me(request: Request, user=Depends(current_user)):
    return envelope(request, UserRead.model_validate(user))
