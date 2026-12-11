"""Real-browser test support; refuses every database except the isolated workflow clone."""

import os
import sys

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from app.models import User  # noqa: E402

url = make_url(os.environ["TEST_DATABASE_URL"])
if url.database != "aerosense_workflows_test":
    raise SystemExit("Refusing to alter roles outside the isolated workflow database")
email = sys.argv[1]
if not email.startswith("phase6-") or not email.endswith("@example.org"):
    raise SystemExit("Refusing to alter a non-workflow identity")
engine = create_engine(url, hide_parameters=True)
with Session(engine) as session:
    user = session.scalar(select(User).where(User.email == email))
    if not user:
        raise SystemExit("Workflow user not found")
    user.role = "admin"
    session.commit()
engine.dispose()
print("Isolated workflow role configured")
