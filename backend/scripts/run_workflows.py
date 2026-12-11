import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "backend"))
from app.core.config import Settings  # noqa: E402

url = make_url(Settings().database_url.get_secret_value()).set(database="aerosense_workflows_test")
assert url.database == "aerosense_workflows_test"
env = {
    **os.environ,
    "TEST_DATABASE_URL": url.render_as_string(hide_password=False),
    "E2E_BASE_URL": "http://localhost:3001",
    "AEROSENSE_REAL_E2E": "1",
    "AEROSENSE_PYTHON": sys.executable,
}
result = subprocess.run(
    [
        "npx.cmd" if os.name == "nt" else "npx",
        "playwright",
        "test",
        "tests/e2e/integration.spec.ts",
        *sys.argv[1:],
    ],
    cwd=root / "frontend",
    env=env,
)
raise SystemExit(result.returncode)
