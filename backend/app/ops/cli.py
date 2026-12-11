"""Explicitly grant an existing active local account admin access for demonstration."""

import argparse
import json
import uuid
from datetime import UTC, datetime

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select

from app.core.config import Settings
from app.database.session import build_engine, session_factory
from app.models import SystemAuditLog, User


def promote_admin(session, email, app_env):
    if app_env == "production":
        raise ValueError("This local-demo command refuses production environments")
    user = session.scalar(select(User).where(User.email == email.lower()).with_for_update())
    if not user or not user.active:
        raise ValueError("An existing active registered account is required")
    if user.role == "admin":
        return {"status": "already_admin", "user_id": str(user.id)}
    user.role = "admin"
    session.add(
        SystemAuditLog(
            actor_id=None,
            action="operator.promote_admin",
            resource_type="user",
            resource_id=user.id,
            request_id=str(uuid.uuid4()),
            occurred_at=datetime.now(UTC),
            redacted_details={"scope": "local_demo"},
        )
    )
    session.commit()
    return {"status": "promoted", "user_id": str(user.id)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--email", required=True, help="Existing registered account; no password on command line"
    )
    args = parser.parse_args()
    try:
        email = str(TypeAdapter(EmailStr).validate_python(args.email))
    except ValidationError:
        raise SystemExit("A valid registered email address is required") from None
    settings = Settings()
    engine = build_engine(settings)
    try:
        with session_factory(engine)() as session:
            print(json.dumps(promote_admin(session, email, settings.app_env)))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
