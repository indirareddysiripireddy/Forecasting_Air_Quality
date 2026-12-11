import hashlib
import json
import math
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models import (
    AirQualityObservation,
    DataSource,
    ForecastRecord,
    ForecastRun,
    IngestionRejection,
    IngestionRun,
    Location,
    MonitoringStation,
    Series,
    SourcePayload,
    WeatherObservation,
)
from app.services.providers.registry import provider_for
from app.services.providers.types import SOURCE_INFO, ProviderError


def source_record(session, code, settings):
    info = SOURCE_INFO[code]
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
    stmt = insert(DataSource).values(code=code, **info, enabled=configured)
    session.execute(
        stmt.on_conflict_do_update(index_elements=["code"], set_={"enabled": configured})
    )
    return session.scalar(select(DataSource).where(DataSource.code == code))


class IngestionService:
    def __init__(self, session, settings, http):
        self.session, self.settings, self.http = session, settings, http

    def ingest(self, location_id, code, *, job_id=None, **params):
        if code not in SOURCE_INFO:
            raise ProviderError("UNKNOWN_PROVIDER", "Unknown ingestion provider")
        location = self.session.get(Location, location_id)
        if not location:
            raise ProviderError("LOCATION_NOT_FOUND", "Ingestion location does not exist")
        source = source_record(self.session, code, self.settings)
        run = IngestionRun(
            source_id=source.id,
            location_id=location.id,
            job_id=job_id,
            started_at=datetime.now(UTC),
            status="running",
            details={"parameters": {k: str(v) for k, v in params.items() if v is not None}},
        )
        self.session.add(run)
        self.session.commit()
        run_id = run.id
        try:
            batch = provider_for(code, self.http, self.settings).fetch(location, **params)
            self.store(run, source, location, batch)
            self.session.commit()
        except ProviderError as exc:
            self.session.rollback()
            run = self.session.get(IngestionRun, run_id)
            run.status, run.error_code, run.finished_at = "failed", exc.code, datetime.now(UTC)
            run.details = {
                **(run.details or {}),
                "message": exc.message,
                "retry_after_seconds": exc.retry_after,
            }
            self.session.commit()
        except Exception:
            self.session.rollback()
            run = self.session.get(IngestionRun, run_id)
            run.status, run.error_code, run.finished_at = (
                "failed",
                "INGESTION_STORAGE_FAILURE",
                datetime.now(UTC),
            )
            self.session.commit()
            raise
        return self.summary(run)

    @staticmethod
    def summary(run):
        return {
            "id": str(run.id),
            "status": run.status,
            "read_count": run.read_count,
            "accepted_count": run.accepted_count,
            "rejected_count": run.rejected_count,
            "duplicate_count": run.duplicate_count,
            "error_code": run.error_code,
            "details": run.details,
        }

    def store(self, run, source, location, batch):
        # Serialize writers for this provider/location without holding locks during network IO.
        lock = int.from_bytes(
            hashlib.sha256(f"{source.id}:{location.id}".encode()).digest()[:8], "big", signed=True
        )
        self.session.execute(select(func.pg_advisory_xact_lock(lock)))
        content = json.dumps(
            batch.raw_payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        digest = hashlib.sha256(content.encode()).hexdigest()
        payload = SourcePayload(
            id=uuid.uuid4(),
            ingestion_run_id=run.id,
            content_hash=digest,
            storage_uri="pending",
            retrieved_at=batch.retrieved_at,
            source_issued_at=batch.issued_at,
            raw_payload=batch.raw_payload,
        )
        payload.storage_uri = f"postgresql://source_payloads/{payload.id}"
        self.session.add(payload)
        self.session.flush()
        accepted = duplicates = 0
        rejected = list(batch.rejections)
        forecast_run = None
        for sample in batch.samples:
            if sample.kind == "external_forecast":
                if forecast_run is None:
                    key = hashlib.sha256(
                        f"{digest}:{batch.retrieved_at.isoformat()}".encode()
                    ).hexdigest()
                    forecast_run = self.session.scalar(
                        select(ForecastRun).where(
                            ForecastRun.source_id == source.id,
                            ForecastRun.location_id == location.id,
                            ForecastRun.external_run_key == key,
                        )
                    )
                    if forecast_run is None:
                        forecast_run = ForecastRun(
                            location_id=location.id,
                            source_id=source.id,
                            kind="external_forecast",
                            external_run_key=key,
                            issued_at=batch.issued_at,
                            available_at=batch.retrieved_at,
                            feature_cutoff_at=None,
                            retrieved_at=batch.retrieved_at,
                            payload_id=payload.id,
                            source_metadata=batch.metadata,
                        )
                        self.session.add(forecast_run)
                        self.session.flush()
                horizon = math.ceil(
                    (sample.observed_at - batch.retrieved_at).total_seconds() / 3600
                )
                if not 1 <= horizon <= 72:
                    rejected.append(
                        {
                            "reason": "FORECAST_OUTSIDE_SUPPORTED_HORIZON",
                            "time": sample.observed_at.isoformat(),
                            "variable": sample.variable,
                        }
                    )
                    continue
                statement = insert(ForecastRecord).values(
                    run_id=forecast_run.id,
                    pollutant_or_weather_code=sample.variable,
                    valid_at=sample.observed_at,
                    horizon_hours=horizon,
                    value=sample.value,
                    unit=sample.unit,
                    quality_flags=sample.flags + ["source_issue_time_unavailable"]
                    if batch.issued_at is None
                    else sample.flags,
                )
                inserted = self.session.execute(
                    statement.on_conflict_do_nothing(
                        index_elements=["run_id", "pollutant_or_weather_code", "valid_at"]
                    ).returning(ForecastRecord.id)
                ).scalar_one_or_none()
                accepted += int(inserted is not None)
                duplicates += int(inserted is None)
                continue
            station = None
            if sample.station:
                station = self.session.scalar(
                    select(MonitoringStation).where(
                        MonitoringStation.source_id == source.id,
                        MonitoringStation.external_id == sample.station.external_id,
                    )
                )
                if station and station.location_id != location.id:
                    rejected.append(
                        {
                            "reason": "STATION_LOCATION_CONFLICT",
                            "station_id": sample.station.external_id,
                        }
                    )
                    continue
                if station is None:
                    station = MonitoringStation(
                        source_id=source.id,
                        location_id=location.id,
                        external_id=sample.station.external_id,
                        name=sample.station.name,
                        operator=sample.station.operator,
                        latitude=sample.station.latitude,
                        longitude=sample.station.longitude,
                    )
                    self.session.add(station)
                    self.session.flush()
            # Location identity prevents two requested cities sharing a model grid key.
            external_key = f"{location.id}:{sample.external_series_key}"
            series = self.session.scalar(
                select(Series).where(
                    Series.source_id == source.id, Series.external_key == external_key
                )
            )
            if series is None:
                series = Series(
                    source_id=source.id,
                    location_id=location.id,
                    station_id=station.id if station else None,
                    external_key=external_key,
                    variable_code=sample.variable,
                    canonical_unit=sample.unit,
                    domain=sample.domain,
                    data_kind=sample.kind,
                    spatial_support="station" if station else "grid",
                    grid_metadata=sample.metadata
                    | {"latitude": sample.latitude, "longitude": sample.longitude},
                )
                self.session.add(series)
                self.session.flush()
            model = AirQualityObservation if sample.domain == "air_quality" else WeatherObservation
            old = self.session.scalar(
                select(model)
                .where(
                    model.series_id == series.id,
                    model.period_start == sample.period_start,
                    model.period_end == sample.period_end,
                )
                .order_by(model.revision.desc())
                .limit(1)
            )
            if (
                old
                and old.value == sample.value
                and old.quality_flags == sample.flags
                and old.latitude == sample.latitude
                and old.longitude == sample.longitude
            ):
                duplicates += 1
                continue
            self.session.add(
                model(
                    series_id=series.id,
                    payload_id=payload.id,
                    period_start=sample.period_start,
                    period_end=sample.period_end,
                    observed_at=sample.observed_at,
                    retrieved_at=sample.retrieved_at or batch.retrieved_at,
                    value=sample.value,
                    raw_unit=sample.raw_unit,
                    quality_flags=sample.flags,
                    revision=old.revision + 1 if old else 1,
                    latitude=sample.latitude,
                    longitude=sample.longitude,
                    timestamp_semantics=sample.timestamp_semantics,
                )
            )
            self.session.flush()
            accepted += 1
        for rejection in rejected:
            self.session.add(
                IngestionRejection(
                    run_id=run.id,
                    payload_id=payload.id,
                    reason=rejection["reason"],
                    row_reference={k: v for k, v in rejection.items() if k != "reason"},
                )
            )
        run.read_count = len(batch.samples) + len(batch.rejections)
        run.accepted_count, run.duplicate_count, run.rejected_count = (
            accepted,
            duplicates,
            len(rejected),
        )
        run.status = (
            "partial"
            if rejected and accepted + duplicates
            else "failed"
            if rejected
            else "succeeded"
        )
        run.error_code = "NO_VALID_DATA" if run.status == "failed" else None
        if not batch.samples and not rejected:
            run.status, run.error_code = "failed", "NO_PROVIDER_COVERAGE"
        run.finished_at = datetime.now(UTC)
        run.details = {
            **(run.details or {}),
            "cache_hit": batch.cache_hit,
            "retrieved_at": batch.retrieved_at.isoformat(),
            "payload_hash": digest,
            "metadata": batch.metadata,
            "kinds": sorted({s.kind for s in batch.samples}),
        }
