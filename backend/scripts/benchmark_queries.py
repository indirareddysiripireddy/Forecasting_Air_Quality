"""Read-only warm current/history query measurements on real local project data."""

import argparse
import json
import statistics
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings  # noqa: E402
from app.models import AirQualityObservation, Location, WeatherObservation  # noqa: E402
from app.repositories.read import ReadRepository  # noqa: E402
from app.schemas import CurrentQuery, HistoryQuery  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("label", choices=["baseline", "optimized"])
args = parser.parse_args()
settings = Settings()
if settings.app_env == "production":
    raise SystemExit("Benchmark only a local development/test environment")
engine = create_engine(settings.database_url.get_secret_value(), hide_parameters=True)
results = {}
with Session(engine) as session:
    location = session.scalar(
        select(Location).where(Location.country_code == "IN").order_by(Location.name)
    )
    if not location:
        raise SystemExit("No real location to benchmark")
    location_id = location.id
    now = datetime.now(UTC)
    current = CurrentQuery(location_id=location.id, source_kind="modelled_estimate")
    history = HistoryQuery(
        location_id=location.id,
        source_kind="modelled_estimate",
        pollutant="pm25",
        start=now - timedelta(days=7),
        end=now,
    )
    repo = ReadRepository(session)
    for name, model, query, is_history in [
        ("air_current", AirQualityObservation, current, False),
        ("weather_current", WeatherObservation, current, False),
        ("air_history_7d", AirQualityObservation, history, True),
    ]:
        stmt = (
            repo.observations(model, query, now, history=is_history)
            .order_by(model.period_end.desc(), model.id)
            .limit(201)
        )
        list(session.scalars(stmt).all())
        timings = []
        for _ in range(12):
            session.expire_all()
            start = time.perf_counter()
            rows = session.scalars(stmt).all()
            timings.append((time.perf_counter() - start) * 1000)
        sql = str(stmt.compile(engine, compile_kwargs={"literal_binds": True}))
        plan = session.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql)).scalar_one()[
            0
        ]
        results[name] = {
            "rows_returned": len(rows),
            "samples_ms": timings,
            "median_ms": statistics.median(timings),
            "p95_ms": sorted(timings)[-1],
            "plan": plan,
        }
engine.dispose()
output = ROOT / "docs/verification" / f"phase7_queries_{args.label}.json"
output.write_text(
    json.dumps(
        {
            "measured_at": now.isoformat(),
            "label": args.label,
            "location_id": str(location_id),
            "method": "12 warm read-only samples; p95 nearest-rank on 12 is max; local microbenchmark, not load SLO",
            "queries": results,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(
    json.dumps(
        {
            name: {k: v for k, v in data.items() if k in {"rows_returned", "median_ms", "p95_ms"}}
            for name, data in results.items()
        },
        indent=2,
    )
)
