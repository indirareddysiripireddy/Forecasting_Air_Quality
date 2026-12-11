"""Bounded provider ingestion during serverless requests; never fabricates evidence."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.data_ingestion.service import IngestionService
from app.models import DataSource, IngestionRun


def refresh_estimates(request, location_id):
    if not request.app.state.settings.serverless_on_demand:
        return
    # Separate short-lived sessions keep provider ingestion independent of route reads.
    for provider in ("open_meteo_air_quality", "open_meteo_weather"):
        with request.app.state.session_factory() as session:
            recent = session.scalar(
                select(IngestionRun.id)
                .join(DataSource)
                .where(
                    IngestionRun.location_id == location_id,
                    DataSource.code == provider,
                    IngestionRun.started_at >= datetime.now(UTC) - timedelta(minutes=10),
                )
                .limit(1)
            )
            if recent:
                continue
            IngestionService(
                session, request.app.state.settings, request.app.state.provider_http
            ).ingest(location_id, provider, past_days=1, forecast_hours=72)
