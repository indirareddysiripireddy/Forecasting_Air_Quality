from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.v1.routes import envelope, pager
from app.core.errors import APIError
from app.core.security import require_admin
from app.database.session import get_session
from app.models import (
    DataSource,
    ForecastRecord,
    ForecastRun,
    IngestionRun,
    Job,
    Location,
    MonitoringStation,
    SystemAuditLog,
    WeatherObservation,
)
from app.repositories.read import ReadRepository
from app.schemas import (
    Envelope,
    ErrorEnvelope,
    IngestionRead,
    LocationRead,
    MeasurementRead,
    PageQuery,
)
from app.schemas.environment import (
    ExternalForecastRead,
    ForecastQuery,
    GeoJSONCollection,
    IngestionRequest,
    JobRead,
    LocationCandidate,
    MapConfig,
    ProviderRead,
    ResolveRequest,
    SearchQuery,
    WeatherHistoryQuery,
)
from app.services.air_quality import AirQualityService, measurement
from app.services.providers.geolocation_service import GeolocationProvider
from app.services.providers.types import SOURCE_INFO

router = APIRouter(
    tags=["environment integration"],
    responses={
        status: {"model": ErrorEnvelope} for status in (400, 401, 403, 404, 409, 422, 429, 500, 503)
    },
)


@router.get("/locations/search", response_model=Envelope[list[LocationCandidate]])
def search(request: Request, query: Annotated[SearchQuery, Query()]):
    data = GeolocationProvider(request.app.state.provider_http).search(query.q, query.country)
    return envelope(request, data, status="available" if data else "empty")


@router.post("/locations/resolve", response_model=Envelope[LocationRead], status_code=201)
def resolve(request: Request, payload: ResolveRequest, session=Depends(get_session)):
    candidate = GeolocationProvider(request.app.state.provider_http).resolve(payload.provider_id)
    values = {k: v for k, v in candidate.items() if k not in {"provider_id", "attribution"}}
    session.execute(
        insert(Location).values(**values).on_conflict_do_nothing(index_elements=["geocoder_ref"])
    )
    location = session.scalar(
        select(Location).where(Location.geocoder_ref == values["geocoder_ref"])
    )
    session.commit()
    return envelope(request, LocationRead.model_validate(location))


@router.get("/sources", response_model=Envelope[list[ProviderRead]])
def sources(request: Request, session=Depends(get_session)):
    settings = request.app.state.settings
    result = []
    for code, info in SOURCE_INFO.items():
        source = session.scalar(select(DataSource).where(DataSource.code == code))
        run = (
            session.scalar(
                select(IngestionRun)
                .where(IngestionRun.source_id == source.id)
                .order_by(IngestionRun.started_at.desc())
                .limit(1)
            )
            if source
            else None
        )
        configured = (
            bool(settings.openaq_api_key.get_secret_value())
            if code == "openaq"
            else bool(
                settings.cpcb_manifest_path
                and (settings.cpcb_dataset_path or settings.cpcb_api_key.get_secret_value())
            )
            if code == "cpcb"
            else True
        )
        capabilities = (
            ["station_observation", "history"]
            if code in {"openaq", "cpcb"}
            else ["modelled_estimate", "history"]
            if code.endswith("archive")
            else ["modelled_estimate", "recent_history", "external_forecast"]
        )
        result.append(
            ProviderRead(
                code=code,
                **info,
                configured=configured,
                capabilities=capabilities,
                status=run.status if run else "not_verified" if configured else "not_configured",
                latest_ingestion_at=run.finished_at if run else None,
                error_code=run.error_code if run else None,
            )
        )
    return envelope(request, result)


@router.post("/admin/ingestion-jobs", response_model=Envelope[JobRead], status_code=202)
def enqueue(
    request: Request,
    payload: IngestionRequest,
    idempotency_key: Annotated[str, Header(min_length=1, max_length=200)],
    admin=Depends(require_admin),
    session=Depends(get_session),
):
    if not session.get(Location, payload.location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Ingestion location does not exist")
    body = payload.model_dump(mode="json")
    key = f"ingestion:{admin.id}:{idempotency_key}"
    statement = insert(Job).values(
        kind="environment_ingestion",
        payload=body,
        idempotency_key=key,
        status="queued",
        run_after=datetime.now(UTC),
    )
    session.execute(statement.on_conflict_do_nothing(index_elements=["idempotency_key"]))
    job = session.scalar(select(Job).where(Job.idempotency_key == key))
    if job.payload != body:
        raise APIError(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was used for another request")
    session.add(
        SystemAuditLog(
            actor_id=admin.id,
            action="ingestion.enqueue",
            resource_type="job",
            resource_id=job.id,
            request_id=request.state.request_id,
            occurred_at=datetime.now(UTC),
            redacted_details={"provider": payload.provider},
        )
    )
    session.commit()
    return envelope(request, JobRead.model_validate(job))


@router.get("/admin/jobs/{job_id}", response_model=Envelope[JobRead])
def job_status(
    request: Request, job_id: UUID, admin=Depends(require_admin), session=Depends(get_session)
):
    job = session.get(Job, job_id)
    if not job:
        raise APIError(404, "JOB_NOT_FOUND", "Job does not exist")
    return envelope(request, JobRead.model_validate(job))


@router.get("/admin/ingestion-status", response_model=Envelope[list[IngestionRead]])
def ingestion_status(
    request: Request,
    query: Annotated[PageQuery, Query()],
    admin=Depends(require_admin),
    session=Depends(get_session),
):
    rows, cursor = pager(request).page(
        session, select(IngestionRun), IngestionRun, query, "ingestion-status"
    )
    return envelope(
        request,
        [IngestionRead.model_validate(row) for row in rows],
        cursor=cursor,
        status="available" if rows else "empty",
    )


@router.get("/forecast/hourly", response_model=Envelope[ExternalForecastRead | None])
def forecast(
    request: Request, query: Annotated[ForecastQuery, Query()], session=Depends(get_session)
):
    if not session.get(Location, query.location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Forecast location does not exist")
    now = datetime.now(UTC)
    run = session.scalar(
        select(ForecastRun)
        .join(ForecastRecord)
        .where(
            ForecastRun.location_id == query.location_id,
            ForecastRun.kind == "external_forecast",
            ForecastRecord.pollutant_or_weather_code == query.pollutant,
            ForecastRecord.valid_at > now,
        )
        .order_by(ForecastRun.retrieved_at.desc(), ForecastRun.id)
        .limit(1)
    )
    if not run:
        return envelope(
            request, None, status="unavailable", warnings=["NO_STORED_EXTERNAL_FORECAST"]
        )
    rows = session.scalars(
        select(ForecastRecord)
        .where(
            ForecastRecord.run_id == run.id,
            ForecastRecord.pollutant_or_weather_code == query.pollutant,
            ForecastRecord.valid_at > now,
            ForecastRecord.valid_at <= now + timedelta(hours=query.horizon_hours),
        )
        .order_by(ForecastRecord.valid_at)
    ).all()
    source = session.get(DataSource, run.source_id)
    data = {
        "id": run.id,
        "location_id": run.location_id,
        "kind": run.kind,
        "issued_at": run.issued_at,
        "retrieved_at": run.retrieved_at,
        "available_at": run.available_at,
        "source_name": source.name,
        "attribution": source.attribution,
        "source_url": source.source_url,
        "source_metadata": run.source_metadata,
        "points": [
            {
                "valid_at": r.valid_at,
                "horizon_hours": r.horizon_hours,
                "variable": r.pollutant_or_weather_code,
                "value": r.value,
                "unit": r.unit,
                "quality_flags": r.quality_flags,
            }
            for r in rows
        ],
    }
    stale = now - run.retrieved_at > timedelta(hours=6)
    incomplete = not rows or rows[-1].valid_at < now + timedelta(
        hours=max(0, query.horizon_hours - 1)
    )
    missing = any(row.value is None for row in rows)
    unavailable = not rows or all(row.value is None for row in rows)
    return envelope(
        request,
        data,
        status="unavailable"
        if unavailable
        else "stale"
        if stale
        else "partial"
        if incomplete or missing
        else "available",
        warnings=["AQI_ENGINE_NOT_IMPLEMENTED"]
        + (["STALE_EXTERNAL_FORECAST"] if stale else [])
        + (["FORECAST_HORIZON_INCOMPLETE"] if incomplete else [])
        + (["MISSING_FORECAST_VALUES"] if missing else []),
    )


@router.get("/weather/history", response_model=Envelope[list[MeasurementRead]])
def weather_history(
    request: Request, query: Annotated[WeatherHistoryQuery, Query()], session=Depends(get_session)
):
    AirQualityService(session, pager(request)).validate_scope(query)
    now = datetime.now(UTC)
    statement = ReadRepository(session).observations(WeatherObservation, query, now, history=True)
    scope = "weather-history:" + query.model_dump_json(exclude={"cursor", "limit"})
    rows, cursor = pager(request).page(
        session, statement, WeatherObservation, query, scope, WeatherObservation.period_end
    )
    return envelope(
        request,
        [measurement(row, now) for row in rows],
        cursor=cursor,
        status="available" if rows else "empty",
    )


@router.get("/geography/map-config", response_model=Envelope[MapConfig])
def map_config(request: Request):
    return envelope(
        request,
        {
            "tile_url": request.app.state.settings.osm_tile_url,
            "attribution": "© OpenStreetMap contributors",
            "attribution_url": "https://www.openstreetmap.org/copyright",
            "usage_policy_url": "https://operations.osmfoundation.org/policies/tiles/",
            "geocoding_provider": "Open-Meteo / GeoNames (public Nominatim is not used)",
            "tile_prefetch_allowed": False,
        },
    )


@router.get("/geography/stations.geojson", response_model=Envelope[GeoJSONCollection])
def station_geojson(request: Request, location_id: UUID, session=Depends(get_session)):
    if not session.get(Location, location_id):
        raise APIError(404, "LOCATION_NOT_FOUND", "Location does not exist")
    rows = session.scalars(
        select(MonitoringStation).where(MonitoringStation.location_id == location_id).limit(1001)
    ).all()
    features = [
        {
            "type": "Feature",
            "id": str(s.id),
            "geometry": {"type": "Point", "coordinates": [s.longitude, s.latitude]},
            "properties": {
                "name": s.name,
                "source_id": str(s.source_id),
                "kind": "station_observation",
                "aqi": None,
            },
        }
        for s in rows[:1000]
    ]
    return envelope(
        request,
        {
            "type": "FeatureCollection",
            "features": features,
            "attribution": "Station metadata: original environmental providers. Basemap: © OpenStreetMap contributors",
        },
        status="available" if features else "empty",
        warnings=["RESULT_TRUNCATED"] if len(rows) > 1000 else [],
    )
