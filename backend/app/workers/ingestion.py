import argparse
import threading
import time
import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import or_, select, update

from app.core.config import Settings
from app.data_ingestion.service import IngestionService
from app.database.session import build_engine, session_factory
from app.models import Job
from app.services.providers.http import DatabaseHttpStore, ProviderHTTP


class IngestionWorker:
    job_kind = "environment_ingestion"

    def __init__(self, sessions, settings, http):
        self.sessions, self.settings, self.http = sessions, settings, http
        self.worker_id = str(uuid.uuid4())

    def claim(self):
        now = datetime.now(UTC)
        with self.sessions.begin() as session:
            session.execute(
                update(Job)
                .where(
                    Job.kind == self.job_kind,
                    Job.status == "running",
                    Job.lease_until < now,
                    Job.attempts >= Job.max_attempts,
                )
                .values(
                    status="dead_letter", last_error="LEASE_ATTEMPTS_EXHAUSTED", lease_until=None
                )
            )
            job = session.scalar(
                select(Job)
                .where(
                    Job.kind == self.job_kind,
                    Job.attempts < Job.max_attempts,
                    or_(
                        (Job.status == "queued") & (Job.run_after <= now),
                        (Job.status == "running") & (Job.lease_until < now),
                    ),
                )
                .order_by(Job.run_after)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if not job:
                return None
            job.status, job.worker_id, job.lease_until = (
                "running",
                self.worker_id,
                now + timedelta(minutes=2),
            )
            job.heartbeat_at = now
            job.attempts += 1
            return job.id, dict(job.payload)

    def heartbeat(self, job_id, stop):
        while not stop.wait(30):
            with self.sessions.begin() as session:
                job = session.get(Job, job_id)
                if not job or job.worker_id != self.worker_id or job.status != "running":
                    return
                job.heartbeat_at = datetime.now(UTC)
                job.lease_until = job.heartbeat_at + timedelta(minutes=2)

    def run_once(self):
        claimed = self.claim()
        if not claimed:
            return None
        job_id, payload = claimed
        stop = threading.Event()
        thread = threading.Thread(target=self.heartbeat, args=(job_id, stop), daemon=True)
        thread.start()
        try:
            result = self.process(payload, job_id)
            success = result["status"] in {"succeeded", "partial"}
            error = result["error_code"]
            retry_delay = (result.get("details") or {}).get("retry_after_seconds") or 60
        except Exception:
            success, error, retry_delay = False, "WORKER_INGESTION_FAILURE", 60
        finally:
            stop.set()
            thread.join(timeout=2)
        with self.sessions.begin() as session:
            job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
            if job.worker_id != self.worker_id:
                return {"id": str(job_id), "status": "lease_lost"}
            terminal = error in {
                "PROVIDER_NOT_CONFIGURED",
                "CPCB_METADATA_REQUIRED",
                "CPCB_METADATA_UNVERIFIED",
                "PROVIDER_AUTH_REQUIRED",
                "HISTORY_UNSUPPORTED",
                "INVALID_RANGE",
                "NO_PROVIDER_COVERAGE",
                "INSUFFICIENT_TRAINING_DATA",
                "INVALID_TRAINING_REQUEST",
            }
            job.status = (
                "succeeded"
                if success
                else "dead_letter"
                if terminal or job.attempts >= job.max_attempts
                else "queued"
            )
            job.last_error = error
            job.run_after = datetime.now(UTC) + timedelta(seconds=retry_delay)
            job.lease_until = None
            return {"id": str(job_id), "status": job.status, "error_code": error}

    def process(self, payload, job_id):
        params = {
            k: payload[k]
            for k in ("past_days", "forecast_hours", "start", "end")
            if payload.get(k) is not None
        }
        for key in ("start", "end"):
            if key in params:
                params[key] = date.fromisoformat(params[key])
        with self.sessions() as session:
            return IngestionService(session, self.settings, self.http).ingest(
                uuid.UUID(payload["location_id"]), payload["provider"], job_id=job_id, **params
            )


def main():
    parser = argparse.ArgumentParser(description="Run durable environmental ingestion jobs")
    parser.add_argument("--once", action="store_true", help="Process at most one job then exit")
    args = parser.parse_args()
    settings = Settings()
    engine = build_engine(settings)
    sessions = session_factory(engine)
    http = ProviderHTTP(settings, DatabaseHttpStore(sessions))
    worker = IngestionWorker(sessions, settings, http)
    try:
        while True:
            result = worker.run_once()
            if result:
                print(result)
            if args.once:
                break
            if not result:
                time.sleep(5)
    except KeyboardInterrupt:
        pass
    finally:
        http.close()
        engine.dispose()


if __name__ == "__main__":
    main()
