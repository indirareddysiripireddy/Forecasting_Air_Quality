"""Request/response endpoint matrix for pytest only; records no payloads or credentials."""

import json
import os
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from starlette.routing import compile_path
from starlette.testclient import TestClient

matrix = defaultdict(lambda: defaultdict(int))
expected = set()
original = TestClient.request


def tracked_request(self, method, url, **kwargs):
    schema = self.app.openapi() if hasattr(self.app, "openapi") else {"paths": {}}
    routes = [
        (verb.upper(), path)
        for path, operations in schema["paths"].items()
        if path.startswith("/api/v1/")
        for verb in operations
        if verb in {"get", "post", "patch", "delete", "put"}
    ]
    expected.update(routes)
    response = original(self, method, url, **kwargs)
    for verb, path in routes:
        if verb == method.upper() and compile_path(path)[0].fullmatch(response.request.url.path):
            matrix[(verb, path)][response.status_code] += 1
            break
    return response


def pytest_configure(config):
    TestClient.request = tracked_request


def pytest_sessionfinish(session, exitstatus):
    rows = [
        {
            "method": method,
            "path": path,
            "statuses": dict(sorted(matrix[(method, path)].items())),
            "requested": bool(matrix[(method, path)]),
            "success_response": any(200 <= code < 300 for code in matrix[(method, path)]),
        }
        for method, path in sorted(expected)
    ]
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "pytest_exit_status": int(exitstatus),
        "operations": rows,
        "total": len(rows),
        "requested": sum(r["requested"] for r in rows),
        "success_response": sum(r["success_response"] for r in rows),
    }
    path = (
        Path(__file__).resolve().parents[2]
        / "docs"
        / "verification"
        / os.environ.get("ENDPOINT_COVERAGE_REPORT", "phase7_endpoint_coverage.json")
    )
    # tests/parents[2] is the repository root.
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def pytest_unconfigure(config):
    TestClient.request = original
