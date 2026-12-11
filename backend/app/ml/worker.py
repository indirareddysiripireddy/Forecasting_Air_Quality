import argparse
import time
from uuid import UUID

from app.core.config import Settings
from app.database.session import build_engine, session_factory
from app.ml.policy import MLUnavailable
from app.ml.training import TrainingService
from app.workers.ingestion import IngestionWorker


class MLWorker(IngestionWorker):
    job_kind = "ml_training"

    def process(self, payload, job_id):
        try:
            with self.sessions() as session:
                report = TrainingService(session, self.settings).train(
                    UUID(payload["dataset_version_id"]),
                    targets=payload["targets"],
                    horizons=payload["horizons"],
                    mode=payload["mode"],
                    job_id=job_id,
                )
            return {
                "status": "failed" if report["status"] == "unavailable" else report["status"],
                "error_code": "INSUFFICIENT_TRAINING_DATA"
                if report["status"] == "unavailable"
                else None,
            }
        except MLUnavailable as exc:
            return {"status": "failed", "error_code": exc.code}


def main():
    parser = argparse.ArgumentParser(description="Process durable ML training jobs outside the API")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    settings = Settings()
    engine = build_engine(settings)
    worker = MLWorker(session_factory(engine), settings, None)
    try:
        while True:
            result = worker.run_once()
            if result:
                print(result, flush=True)
            if args.once:
                break
            if not result:
                time.sleep(5)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
