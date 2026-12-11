import argparse
import json
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import Settings
from app.data_ingestion.service import IngestionService
from app.database.session import build_engine, session_factory
from app.models import Location
from app.schemas.environment import IngestionRequest
from app.services.providers.geolocation_service import GeolocationProvider
from app.services.providers.http import DatabaseHttpStore, ProviderHTTP
from app.services.providers.types import SOURCE_INFO, ProviderError


def main():
    parser = argparse.ArgumentParser(description="Operator-only real environmental data ingestion")
    parser.add_argument(
        "--search", help="Search verified candidates without creating a database location"
    )
    parser.add_argument(
        "--resolve-id", type=int, help="Resolve and save an Open-Meteo/GeoNames location ID"
    )
    parser.add_argument("--country", default="IN")
    parser.add_argument("--location-id", type=UUID)
    parser.add_argument("--provider", choices=list(SOURCE_INFO))
    parser.add_argument("--past-days", type=int, default=1)
    parser.add_argument("--forecast-hours", type=int, default=72)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    args = parser.parse_args()
    settings = Settings()
    engine = build_engine(settings)
    sessions = session_factory(engine)
    http = ProviderHTTP(settings, DatabaseHttpStore(sessions))
    try:
        if args.search:
            print(json.dumps(GeolocationProvider(http).search(args.search, args.country), indent=2))
            return
        if args.resolve_id:
            candidate = GeolocationProvider(http).resolve(args.resolve_id)
            values = {k: v for k, v in candidate.items() if k not in {"provider_id", "attribution"}}
            with sessions.begin() as session:
                session.execute(
                    insert(Location)
                    .values(**values)
                    .on_conflict_do_nothing(index_elements=["geocoder_ref"])
                )
                location = session.scalar(
                    select(Location).where(Location.geocoder_ref == values["geocoder_ref"])
                )
                print(
                    json.dumps(
                        {
                            "id": str(location.id),
                            "name": location.name,
                            "latitude": location.latitude,
                            "longitude": location.longitude,
                        }
                    )
                )
            return
        if not args.location_id or not args.provider:
            parser.error("Use --search, --resolve-id, or both --location-id and --provider")
        request = IngestionRequest(
            location_id=args.location_id,
            provider=args.provider,
            past_days=args.past_days,
            forecast_hours=args.forecast_hours,
            start=args.start,
            end=args.end,
        )
        with sessions() as session:
            result = IngestionService(session, settings, http).ingest(
                request.location_id,
                request.provider,
                **request.model_dump(exclude={"location_id", "provider"}),
            )
        print(json.dumps(result, indent=2))
        if result["status"] == "failed":
            raise SystemExit(1)
    except ProviderError as exc:
        print(json.dumps({"status": "unavailable", "error_code": exc.code, "message": exc.message}))
        raise SystemExit(1) from None
    finally:
        http.close()
        engine.dispose()


if __name__ == "__main__":
    main()
