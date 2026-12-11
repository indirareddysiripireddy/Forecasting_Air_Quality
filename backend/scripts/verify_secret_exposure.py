"""Read-only exact-secret scan; reports paths/counts, never secret values."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--phase",
    choices=["phase7", "phase8", "stitch", "public_sections", "live_accounts"],
    default="phase7",
)
args = parser.parse_args()
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import Settings  # noqa: E402

settings = Settings()
secrets = {
    "database_url": settings.database_url.get_secret_value(),
    "database_password": make_url(settings.database_url.get_secret_value()).password,
    "jwt_signing_secret": settings.jwt_signing_secret.get_secret_value(),
    "openaq_api_key": settings.openaq_api_key.get_secret_value(),
    "cpcb_api_key": settings.cpcb_api_key.get_secret_value(),
    "artifact_signing_secret": settings.ml_artifact_signing_secret.get_secret_value()
    if settings.ml_artifact_signing_secret
    else None,
}
docker_config = ROOT / ".env.docker"
if docker_config.exists():
    for name, value in dotenv_values(docker_config).items():
        if name in {
            "POSTGRES_PASSWORD",
            "JWT_SIGNING_SECRET",
            "ML_ARTIFACT_SIGNING_SECRET",
            "OPENAQ_API_KEY",
            "CPCB_API_KEY",
        }:
            secrets["docker_" + name.lower()] = value
frontend_config = ROOT / "frontend/.env.local"
if frontend_config.exists():
    for name, value in dotenv_values(frontend_config).items():
        if any(word in name for word in ("TOKEN", "SECRET", "KEY")):
            secrets["frontend_" + name.lower()] = value
cloud = ROOT / ".local/cloud-api"
for filename in (".env.production", ".env.local"):
    config = cloud / filename
    if config.exists():
        for name, value in dotenv_values(config).items():
            if value and any(
                word in name
                for word in ("TOKEN", "SECRET", "PASSWORD", "KEY", "DATABASE_URL", "POSTGRES_URL")
            ):
                secrets["cloud_" + name.lower()] = value
                if "URL" in name:
                    try:
                        secrets["cloud_database_password"] = make_url(value).password
                    except Exception:
                        pass
cloud_auth = cloud / ".env.auth-private.json"
if cloud_auth.exists():
    secrets.update({"cloud_auth_" + k: v for k, v in json.loads(cloud_auth.read_text()).items()})
needles = {k: v.encode() for k, v in secrets.items() if v and len(v) >= 8}
paths = [
    ROOT / p for p in subprocess.check_output(["rg", "--files"], cwd=ROOT, text=True).splitlines()
]
paths.extend((ROOT / "frontend/.next/static").rglob("*"))
findings = []
checked = 0
for path in paths:
    if not path.is_file():
        continue
    data = path.read_bytes()
    checked += 1
    for name, needle in needles.items():
        if needle in data:
            findings.append({"path": path.relative_to(ROOT).as_posix(), "secret_type": name})
report = {
    "files_checked": checked,
    "findings": findings,
    "scope": "Configured exact secrets of at least eight characters in rg-visible source/docs and built public static assets. Ignored private files intentionally excluded. Not a general credential detector or penetration test.",
}
(ROOT / "docs/verification" / f"{args.phase}_secret_scan.json").write_text(
    json.dumps(report, indent=2) + "\n", encoding="utf-8"
)
print(json.dumps(report, indent=2))
raise SystemExit(bool(findings))
