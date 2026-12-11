import argparse
import json
from uuid import UUID

from app.core.config import ROOT, Settings
from app.database.session import build_engine, session_factory
from app.ml.policy import HORIZONS, MLUnavailable


def main():
    parser = argparse.ArgumentParser(
        description="AeroSense reproducible ML pipeline; no synthetic production data"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("--location-id", type=UUID, required=True)
    collect.add_argument("--days", type=int, default=92)
    collect.add_argument("--provider", action="append")
    export = commands.add_parser("export")
    export.add_argument("--location-id", type=UUID, required=True)
    export.add_argument(
        "--kind",
        choices=["station_observation", "modelled_estimate"],
        default="station_observation",
    )
    export.add_argument("--air-source", default="openaq")
    export.add_argument("--weather-source", default="open_meteo_weather")
    train = commands.add_parser("train")
    train.add_argument("--dataset-id", type=UUID, required=True)
    train.add_argument("--target", action="append")
    train.add_argument("--horizon", type=int, action="append")
    train.add_argument("--mode", choices=["strict", "retrospective_research"], default="strict")
    predict = commands.add_parser("predict")
    predict.add_argument("--location-id", type=UUID, required=True)
    predict.add_argument("--target", default="pm25")
    predict.add_argument("--horizon", type=int, default=24)
    predict.add_argument("--experimental", action="store_true")
    predict.add_argument("--model-version")
    monitor = commands.add_parser("monitor")
    monitor.add_argument("--model-version", required=True)
    publish = commands.add_parser("report")
    publish.add_argument("--output", default=str(ROOT / "docs" / "reports" / "phase4"))
    args = parser.parse_args()
    settings = Settings()
    engine = build_engine(settings)
    sessions = session_factory(engine)
    try:
        if args.command == "collect":
            from app.ml.collection import collect_history
            from app.services.providers.http import DatabaseHttpStore, ProviderHTTP

            http = ProviderHTTP(settings, DatabaseHttpStore(sessions))
            try:
                result = collect_history(
                    sessions,
                    settings,
                    http,
                    args.location_id,
                    days=args.days,
                    providers=args.provider or ("open_meteo_air_quality", "open_meteo_weather"),
                )
            finally:
                http.close()
        else:
            with sessions() as session:
                if args.command == "export":
                    from app.ml.datasets import export_dataset

                    dataset = export_dataset(
                        session,
                        settings,
                        args.location_id,
                        air_source=args.air_source,
                        kind=args.kind,
                        weather_source=args.weather_source,
                    )
                    result = {
                        "dataset_version_id": str(dataset.id),
                        "checksum": dataset.checksum,
                        "row_count": dataset.row_count,
                        "period_start": str(dataset.period_start),
                        "period_end": str(dataset.period_end),
                        "quality": dataset.provenance["quality"],
                    }
                elif args.command == "train":
                    from app.ml.training import TrainingService

                    result = TrainingService(session, settings).train(
                        args.dataset_id,
                        targets=args.target or ("pm25", "pm10"),
                        horizons=args.horizon or HORIZONS,
                        mode=args.mode,
                    )
                elif args.command == "predict":
                    from app.ml.prediction import PredictionService

                    result = PredictionService(session, settings).predict(
                        args.location_id,
                        args.target,
                        args.horizon,
                        experimental=args.experimental,
                        model_version=args.model_version,
                    )
                elif args.command == "report":
                    from app.ml.reporting import export_evaluation_report

                    result = export_evaluation_report(session, settings, args.output)
                else:
                    from app.ml.monitoring import MonitoringService

                    result = MonitoringService(session, settings).evaluate(args.model_version)
        print(json.dumps(result, indent=2, default=str, allow_nan=False))
        if result.get("status") == "unavailable":
            raise SystemExit(2)
    except MLUnavailable as exc:
        print(
            json.dumps(
                {
                    "status": "unavailable",
                    "error_code": exc.code,
                    "reason": exc.message,
                    "details": exc.details,
                }
            )
        )
        raise SystemExit(2) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
