import os
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.core.config import Settings  # noqa: E402

settings = Settings()
os.environ["DATABASE_URL"] = (
    make_url(settings.database_url.get_secret_value())
    .set(database="aerosense_workflows_test")
    .render_as_string(hide_password=False)
)
os.environ["APP_ENV"] = "test"
os.environ["CORS_ORIGINS"] = "http://localhost:3001"
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

command.upgrade(Config(str(Path(__file__).resolve().parents[2] / "backend/alembic.ini")), "head")
import uvicorn  # noqa: E402

uvicorn.run(
    "app.main:create_app",
    factory=True,
    host="127.0.0.1",
    port=8001,
    access_log=False,
    proxy_headers=False,
)
