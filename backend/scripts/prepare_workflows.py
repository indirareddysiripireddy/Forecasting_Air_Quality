"""Create an isolated workflow database from real stored project data. No production writes."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings  # noqa: E402

settings = Settings()
if settings.app_env == "production":
    raise SystemExit("Refusing to clone a production environment")
url = make_url(settings.database_url.get_secret_value())
target = "aerosense_workflows_test"
if url.host not in {"localhost", "127.0.0.1", "::1"}:
    raise SystemExit("Workflow preparation requires a local development database")
assert target.endswith("_test") and target != url.database
engine = create_engine(
    url.set(database="postgres"), isolation_level="AUTOCOMMIT", hide_parameters=True
)
with engine.connect() as connection:
    exists = connection.scalar(
        text("SELECT 1 FROM pg_database WHERE datname=:name"), {"name": target}
    )
    if not exists:
        connection.exec_driver_sql('CREATE DATABASE "aerosense_workflows_test"')
engine.dispose()
if not exists:
    env = {**os.environ, "PGPASSWORD": url.password}
    common = ["-h", url.host, "-p", str(url.port), "-U", url.username]
    archive = ROOT / ".local" / "phase6-real.dump"
    archive.parent.mkdir(parents=True, exist_ok=True)

    def pg_tool(name):
        configured = os.environ.get("AEROSENSE_PG_BIN")
        found = Path(configured) / name if configured else ROOT / ".local" / "pgsql" / "bin" / name
        return str(found) if found.exists() else shutil.which(name) or name

    subprocess.run(
        [
            pg_tool("pg_dump.exe" if os.name == "nt" else "pg_dump"),
            *common,
            "-d",
            url.database,
            "-Fc",
            "-f",
            str(archive),
        ],
        env=env,
        check=True,
    )
    subprocess.run(
        [
            pg_tool("pg_restore.exe" if os.name == "nt" else "pg_restore"),
            *common,
            "-d",
            target,
            "--no-owner",
            "--no-privileges",
            str(archive),
        ],
        env=env,
        check=True,
    )
print("Isolated real-data workflow database ready; production data preserved")
