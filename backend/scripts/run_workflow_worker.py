import os
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.core.config import Settings  # noqa: E402

url = make_url(Settings().database_url.get_secret_value()).set(database="aerosense_workflows_test")
os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
os.environ["APP_ENV"] = "test"
from app.workers.ingestion import main  # noqa: E402

main()
