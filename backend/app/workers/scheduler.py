"""Opt-in application scheduler. Nothing is scheduled until an operator runs it."""

import argparse
import time
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert

from app.core.config import Settings
from app.database.session import build_engine, session_factory
from app.models import Job, Location
from app.schemas.environment import IngestionRequest
from app.services.providers.types import SOURCE_INFO


def enqueue_refresh(session, location_ids, providers, *, interval_seconds=3600, now=None):
    if interval_seconds < 300:
        raise ValueError("Refresh intervals must be at least five minutes")
    now = now or datetime.now(UTC)
    slot = int(now.timestamp()) // interval_seconds
    created = []
    for location_id in location_ids:
        if not session.get(Location, location_id):
            raise ValueError("Scheduled location does not exist")
        for code in providers:
            if code == "open_meteo_weather_archive":
                raise ValueError("Reanalysis requires explicit backfill dates, not live scheduling")
            payload = IngestionRequest(location_id=location_id, provider=code).model_dump(
                mode="json"
            )
            statement = insert(Job).values(
                kind="environment_ingestion",
                payload=payload,
                idempotency_key=f"refresh:{location_id}:{code}:{interval_seconds}:{slot}",
                status="queued",
                run_after=now,
            )
            identifier = session.execute(
                statement.on_conflict_do_nothing(index_elements=["idempotency_key"]).returning(
                    Job.id
                )
            ).scalar_one_or_none()
            if identifier:
                created.append(str(identifier))
    return created


def main():
    parser = argparse.ArgumentParser(
        description="Opt-in periodic ingestion enqueueing for explicit locations"
    )
    parser.add_argument("--location-id", type=UUID, action="append", required=True)
    parser.add_argument("--provider", choices=list(SOURCE_INFO), action="append")
    parser.add_argument("--interval-seconds", type=int, default=3600)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    engine = build_engine(Settings())
    sessions = session_factory(engine)
    try:
        while True:
            with sessions.begin() as session:
                created = enqueue_refresh(
                    session,
                    args.location_id,
                    args.provider or ["open_meteo_air_quality", "open_meteo_weather"],
                    interval_seconds=args.interval_seconds,
                )
                print({"enqueued_jobs": created}, flush=True)
            if args.once:
                break
            time.sleep(min(60, args.interval_seconds))
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
