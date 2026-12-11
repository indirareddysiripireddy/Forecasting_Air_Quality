from datetime import UTC, datetime, timedelta

from app.core.errors import APIError
from app.models import AirQualityObservation
from app.repositories.read import ReadRepository
from app.schemas import CurrentRead, LocationRead, MeasurementRead, Provenance
from app.services.quality import rejected_flags


def measurement(row, now):
    series = row.series
    support = series.station or series.location
    missing = row.value is None
    rejected = (
        bool(rejected_flags(row.quality_flags, series.data_kind, allow_unknown_period=True))
        and not missing
    )
    stale = now - row.period_end > timedelta(hours=2)
    return MeasurementRead(
        id=row.id,
        variable=series.variable_code,
        value=None if rejected else row.value,
        unit=series.canonical_unit,
        raw_unit=row.raw_unit,
        period_start=row.period_start,
        period_end=row.period_end,
        observed_at=row.observed_at or row.period_end,
        timestamp_semantics=row.timestamp_semantics or "unknown",
        revision=row.revision,
        quality_flags=row.quality_flags,
        status="missing"
        if missing
        else "rejected"
        if rejected
        else "stale"
        if stale
        else "available",
        reason="NO_VALID_VALUE"
        if missing
        else "PROVIDER_QUALITY_REJECTED"
        if rejected
        else "OLDER_THAN_TWO_HOURS"
        if stale
        else None,
        provenance=Provenance(
            source_id=series.source_id,
            source_name=series.source.name,
            source_url=series.source.source_url,
            attribution=series.source.attribution,
            license_url=series.source.license_url,
            kind=series.data_kind,
            station_id=series.station_id,
            spatial_support=series.spatial_support,
            coordinates={
                "latitude": row.latitude if row.latitude is not None else support.latitude,
                "longitude": row.longitude if row.longitude is not None else support.longitude,
            },
            grid_metadata=series.grid_metadata,
            retrieved_at=row.retrieved_at,
        ),
    )


class AirQualityService:
    def __init__(self, session, pager):
        self.repo, self.pager = ReadRepository(session), pager

    def validate_scope(self, query):
        location = self.repo.location(query.location_id)
        if not location:
            raise APIError(404, "LOCATION_NOT_FOUND", "Location does not exist")
        if query.station_id:
            station = self.repo.station(query.station_id)
            if not station or station.location_id != location.id:
                raise APIError(404, "STATION_NOT_FOUND", "Station does not belong to this location")
            if query.source_kind != "station_observation":
                raise APIError(
                    400, "INVALID_SOURCE_SCOPE", "Grid estimates cannot select a station"
                )
        return location

    def current(self, query):
        location = self.validate_scope(query)
        now = datetime.now(UTC)
        air, weather = self.repo.current(query, now)
        warnings = ["AQI_ENGINE_NOT_IMPLEMENTED"]
        if len(air) > 200 or len(weather) > 200:
            warnings.append("RESULT_TRUNCATED_SELECT_STATION")
        readings = [measurement(row, now) for row in air[:200]]
        weather_readings = [measurement(row, now) for row in weather[:200]]
        all_values = readings + weather_readings
        if not all_values:
            warnings.append("NO_STORED_OBSERVATIONS")
            status = "unavailable"
        elif all(m.status in {"missing", "rejected"} for m in all_values):
            warnings.append("NO_VALID_VALUES")
            status = "unavailable"
        elif all(m.status == "stale" for m in all_values):
            status = "stale"
        elif any(m.status != "available" for m in all_values) or len(warnings) > 1:
            status = "partial"
        else:
            status = "available"
        return (
            CurrentRead(
                location=LocationRead.model_validate(location),
                measurements=readings,
                weather=weather_readings,
                freshness={"policy": "two_hour_limit", "max_age_seconds": 7200},
            ),
            status,
            warnings,
        )

    def history(self, query):
        self.validate_scope(query)
        now = datetime.now(UTC)
        stmt = self.repo.observations(AirQualityObservation, query, now, history=True)
        scope = "history:" + query.model_dump_json(exclude={"cursor", "limit"})
        rows, cursor = self.pager.page(
            self.repo.session,
            stmt,
            AirQualityObservation,
            query,
            scope,
            AirQualityObservation.period_end,
        )
        return [measurement(row, now) for row in rows], cursor
