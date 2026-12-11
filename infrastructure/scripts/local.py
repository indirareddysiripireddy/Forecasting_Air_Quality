"""Foreground local commands; no hidden credential output or automatic data seeding."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "migrate",
            "api",
            "frontend",
            "standalone",
            "ingestion",
            "ml-worker",
            "alerts",
        ],
    )
    args = parser.parse_args()
    python = (
        ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    if not python.exists():
        raise SystemExit(
            "Create the root .venv and install backend/requirements.lock.txt first."
        )
    env = {**os.environ, "PYTHONPATH": str(ROOT / "backend")}
    commands = {
        "migrate": [
            str(python),
            "-m",
            "alembic",
            "-c",
            "backend/alembic.ini",
            "upgrade",
            "head",
        ],
        "api": [
            str(python),
            "-m",
            "uvicorn",
            "app.main:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--no-access-log",
            "--no-proxy-headers",
        ],
        "ingestion": [str(python), "-m", "app.workers.ingestion"],
        "ml-worker": [str(python), "-m", "app.ml.worker"],
        "alerts": [str(python), "-m", "app.workers.alerts"],
    }
    cwd = ROOT
    if args.command == "frontend":
        commands["frontend"] = ["npm.cmd" if os.name == "nt" else "npm", "run", "start"]
        cwd = ROOT / "frontend"
    if args.command == "standalone":
        frontend = ROOT / "frontend"
        bundle = frontend / ".next/standalone"
        if not (bundle / "server.js").is_file():
            raise SystemExit("Build frontend with NEXT_STANDALONE=1 first.")
        # Next.js intentionally omits public/static assets from its standalone copy.
        shutil.copytree(frontend / "public", bundle / "public", dirs_exist_ok=True)
        shutil.copytree(
            frontend / ".next/static", bundle / ".next/static", dirs_exist_ok=True
        )
        commands["standalone"] = ["node", str(bundle / "server.js")]
        env.update(HOSTNAME="127.0.0.1", PORT="3000", NEXT_TELEMETRY_DISABLED="1")
        cwd = bundle
    try:
        raise SystemExit(subprocess.call(commands[args.command], cwd=cwd, env=env))
    except KeyboardInterrupt:
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()
