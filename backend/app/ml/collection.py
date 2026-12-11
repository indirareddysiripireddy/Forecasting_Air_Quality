from datetime import UTC, datetime, timedelta

from app.data_ingestion.service import IngestionService
from app.ml.policy import MLUnavailable


def collect_history(
    sessions,
    settings,
    http,
    location_id,
    *,
    days=92,
    providers=("open_meteo_air_quality", "open_meteo_weather"),
):
    if not 1 <= days <= 730:
        raise MLUnavailable(
            "INVALID_COLLECTION_RANGE", "Use an explicitly bounded historical collection window"
        )
    start = datetime.now(UTC).date() - timedelta(days=days)
    last = datetime.now(UTC).date() - timedelta(days=1)
    results = []
    while start <= last:
        end = min(last, start + timedelta(days=30))
        for provider in providers:
            print(f"Collecting {provider}: {start} to {end}", flush=True)
            with sessions() as session:
                result = IngestionService(session, settings, http).ingest(
                    location_id, provider, start=start, end=end
                )
            results.append({"provider": provider, "start": str(start), "end": str(end), **result})
        start = end + timedelta(days=1)
    return {
        "status": "succeeded" if all(r["status"] == "succeeded" for r in results) else "partial",
        "runs": results,
        "note": "Historical retrieval does not establish point-in-time publication availability.",
    }
