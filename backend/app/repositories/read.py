from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AirQualityObservation,
    AlertRule,
    Location,
    ModelVersion,
    MonitoringStation,
    Series,
    User,
    WeatherObservation,
)


class ReadRepository:
    def __init__(self, session: Session):
        self.session = session

    def location(self, location_id):
        return self.session.get(Location, location_id)

    def station(self, station_id):
        return self.session.get(MonitoringStation, station_id)

    def locations(self, query):
        stmt = select(Location)
        if query.country != "ALL":
            stmt = stmt.where(Location.country_code == query.country)
        if query.q:
            stmt = stmt.where(Location.name.ilike(f"%{query.q}%", escape="\\"))
        return stmt

    def stations(self, query):
        stmt = select(MonitoringStation).where(MonitoringStation.location_id == query.location_id)
        if query.source_id:
            stmt = stmt.where(MonitoringStation.source_id == query.source_id)
        return stmt

    def models(self, query):
        stmt = select(ModelVersion).options(joinedload(ModelVersion.training_run))
        if query.target:
            stmt = stmt.where(ModelVersion.target == query.target)
        if query.horizon_hours:
            stmt = stmt.where(ModelVersion.horizon_hours == query.horizon_hours)
        return stmt

    def alerts(self, user_id):
        return select(AlertRule).where(AlertRule.user_id == user_id, AlertRule.deleted_at.is_(None))

    def user_by_email(self, email):
        return self.session.scalar(select(User).where(User.email == email.lower()))

    def observations(self, model, query, now, history=False):
        # Rank revisions before pagination. A null correction must not revive an old value.
        stmt = (
            select(
                model.id.label("oid"),
                func.row_number()
                .over(
                    partition_by=(model.series_id, model.period_start, model.period_end),
                    order_by=model.revision.desc(),
                )
                .label("revision_rank"),
            )
            .join(Series, Series.id == model.series_id)
            .where(
                Series.location_id == query.location_id,
                Series.data_kind == query.source_kind,
                model.period_end <= now,
                model.retrieved_at <= now,
            )
        )
        if query.station_id:
            stmt = stmt.where(Series.station_id == query.station_id)
        if history:
            stmt = stmt.where(
                Series.variable_code == (getattr(query, "pollutant", None) or query.variable),
                model.period_end >= query.start,
                model.period_end < query.end,
            )
        revisions = stmt.subquery()
        latest = select(revisions.c.oid).where(revisions.c.revision_rank == 1)
        if not history:
            # One indexed seek per scoped series, rather than ranking its entire history.
            latest_id = (
                select(model.id)
                .where(
                    model.series_id == Series.id, model.period_end <= now, model.retrieved_at <= now
                )
                .order_by(model.period_end.desc(), model.period_start.desc(), model.revision.desc())
                .correlate(Series)
                .limit(1)
                .scalar_subquery()
            )
            latest = (
                select(latest_id)
                .select_from(Series)
                .where(
                    Series.location_id == query.location_id, Series.data_kind == query.source_kind
                )
            )
            if query.station_id:
                latest = latest.where(Series.station_id == query.station_id)
        return (
            select(model)
            .where(model.id.in_(latest))
            .options(
                joinedload(model.series).joinedload(Series.source),
                joinedload(model.series).joinedload(Series.location),
                joinedload(model.series).joinedload(Series.station),
            )
        )

    def current(self, query, now):
        # Bounded current read; caller reports truncation rather than hiding it.
        result = []
        for model in (AirQualityObservation, WeatherObservation):
            stmt = self.observations(model, query, now).order_by(model.period_end.desc(), model.id)
            result.append(list(self.session.scalars(stmt.limit(201))))
        return result
