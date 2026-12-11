import uuid

import pytest
from sqlalchemy import func, select

from app.models import SystemAuditLog, User
from app.ops.cli import promote_admin

from .test_postgresql import account

pytestmark = pytest.mark.integration


def test_explicit_local_operator_grant_is_audited_and_idempotent(pg_client, db):
    user_id, headers = account(pg_client)
    assert pg_client.get("/api/v1/admin/system-status", headers=headers).status_code == 403
    result = promote_admin(db, "TEST-ONE@EXAMPLE.ORG", "test")
    assert result == {"status": "promoted", "user_id": user_id}
    assert pg_client.get("/api/v1/admin/system-status", headers=headers).status_code == 200
    assert promote_admin(db, "test-one@example.org", "test")["status"] == "already_admin"
    assert (
        db.scalar(
            select(func.count())
            .select_from(SystemAuditLog)
            .where(SystemAuditLog.action == "operator.promote_admin")
        )
        == 1
    )


@pytest.mark.parametrize("inactive", [True, False])
def test_local_grant_requires_existing_active_account(pg_client, db, inactive):
    email = "absent@example.org"
    if inactive:
        user_id, _ = account(pg_client)
        db.get(User, uuid.UUID(user_id)).active = False
        db.flush()
        email = "test-one@example.org"
    with pytest.raises(ValueError, match="existing active"):
        promote_admin(db, email, "test")
