"""Build an ignored, reproducible, credential-free FastAPI deployment directory."""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / ".local" / "cloud-api"
DEST.mkdir(parents=True, exist_ok=True)
shutil.copytree(
    ROOT / "backend/app",
    DEST / "app",
    dirs_exist_ok=True,
    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
)
shutil.copy2(ROOT / "backend/alembic.ini", DEST / "alembic.ini")
shutil.copy2(ROOT / "frontend/src/lib/city-catalog.json", DEST / "cities.json")
(DEST / "cloud_runtime.py").write_text(
    """import os
import certifi
from sqlalchemy.engine import make_url

def configure():
    raw=os.environ.get("DATABASE_URL_UNPOOLED") or os.environ["DATABASE_URL"]
    url=make_url(raw).set(drivername="postgresql+psycopg")
    query=dict(url.query)
    query.update(sslmode="verify-full", sslrootcert=certifi.where())
    os.environ["DATABASE_URL"]=url.set(query=query).render_as_string(hide_password=False)
""",
    encoding="utf-8",
)
(DEST / "index.py").write_text(
    "from cloud_runtime import configure\nconfigure()\nfrom app.main import create_app\n\napp = create_app()\n",
    encoding="utf-8",
)
(DEST / "pyproject.toml").write_text(
    '[project]\nname="aerosense-cloud-api"\nversion="0.1.0"\nrequires-python="==3.12.*"\n',
    encoding="utf-8",
)
packages = {
    "fastapi",
    "uvicorn",
    "pydantic",
    "pydantic-settings",
    "sqlalchemy",
    "psycopg",
    "psycopg-binary",
    "alembic",
    "pyjwt",
    "pwdlib",
    "argon2-cffi",
    "email-validator",
    "httpx",
    "certifi",
    "tzdata",
}
lines = [
    line
    for line in (ROOT / "backend/requirements.lock.txt").read_text().splitlines()
    if line.split("==")[0].lower() in packages
]
(DEST / "requirements.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
(DEST / "pyproject.toml").write_text(
    '[project]\nname="aerosense-cloud-api"\nversion="0.1.0"\nrequires-python="==3.12.*"\ndependencies='
    + json.dumps(lines)
    + "\n",
    encoding="utf-8",
)
(DEST / "vercel.json").write_text(
    json.dumps(
        {
            "framework": "fastapi",
            "regions": ["sin1"],
            "buildCommand": "python migrate.py",
            "functions": {"index.py": {"maxDuration": 60}},
        },
        indent=2,
    ),
    encoding="utf-8",
)
(DEST / ".vercelignore").write_text(".env*\n__pycache__\n*.pyc\n", encoding="utf-8")
(DEST / "migrate.py").write_text(
    """from cloud_runtime import configure
configure()
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL
from alembic import command
from alembic.config import Config
from sqlalchemy.dialects.postgresql import insert
from app.core.config import Settings
from app.database.session import build_engine
from app.models import Location

config=Config("alembic.ini")
config.set_main_option("script_location", "app/database/migrations")
command.upgrade(config,"head")
engine=build_engine(Settings())
with engine.begin() as connection:
    for row in json.loads(Path("cities.json").read_text()):
        values={key:row[key] for key in ["name","country_code","region","latitude","longitude","timezone","geocoder_ref"]}
        values["id"]=uuid5(NAMESPACE_URL,"aerosense:"+row["geocoder_ref"])
        connection.execute(insert(Location).values(**values).on_conflict_do_nothing(index_elements=["geocoder_ref"]))
engine.dispose()
print("Database migrations complete; verified city metadata installed. No user or observation data was seeded.")
""",
    encoding="utf-8",
)
print("Prepared .local/cloud-api without credentials, datasets or model artifacts.")
