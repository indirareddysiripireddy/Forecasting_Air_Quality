"""Optional local in-app evaluator. Never sends email or fabricates missing AQI."""

import argparse
import time

from sqlalchemy import select

from app.core.config import Settings
from app.database.session import build_engine, session_factory
from app.models import AlertRule
from app.services.alerts import evaluate_owned


def run_once(sessions):
    with sessions() as session:
        users = session.scalars(
            select(AlertRule.user_id)
            .where(AlertRule.enabled.is_(True), AlertRule.deleted_at.is_(None))
            .distinct()
        ).all()
    total = 0
    for user_id in users:
        with sessions() as session:
            result = evaluate_owned(session, user_id)
            total += sum(row["status"] == "triggered" for row in result["rules"])
    return {"users_evaluated": len(users), "new_in_app_events": total}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    engine = build_engine(Settings())
    try:
        while True:
            print(run_once(session_factory(engine)), flush=True)
            if args.once:
                break
            time.sleep(60)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
