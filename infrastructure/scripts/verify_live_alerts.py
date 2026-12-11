"""Explicit live verification using genuine observations; synthetic identity is removed afterwards."""

import argparse
import json
import secrets
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--run-against-live", action="store_true", required=True)
args = parser.parse_args()
ROOT = Path(__file__).resolve().parents[2]
BASE = "https://aerosense-ai-eight.vercel.app/api/v1/"
token = None


def request(path, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(
        BASE + path,
        headers=headers,
        data=json.dumps(body).encode() if body is not None else None,
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


email = f"deployment-check-{uuid4()}@example.org"
password = secrets.token_urlsafe(40)
user = request(
    "auth/register",
    {"email": email, "password": password, "display_name": "Live alert verification"},
)["data"]
cleanup = ROOT / ".local/live-verification-users.json"
users = json.loads(cleanup.read_text()) if cleanup.exists() else []
cleanup.write_text(json.dumps([*users, {"id": user["id"], "email": email}]))
token = request("auth/login", {"email": email, "password": password})["data"][
    "access_token"
]
city = next(
    c
    for c in request("air-quality/locations?country=ALL&limit=200")["data"]
    if c["name"] == "New Delhi"
)
request(
    "air-quality/current?"
    + urllib.parse.urlencode(
        {"location_id": city["id"], "source_kind": "modelled_estimate"}
    )
)
now = datetime.now(UTC)
candidate = None
for pollutant in ("o3", "pm25", "pm10", "no2", "so2", "co"):
    params = {
        "location_id": city["id"],
        "source_kind": "modelled_estimate",
        "pollutant": pollutant,
        "start": (now - timedelta(hours=6)).isoformat(),
        "end": now.isoformat(),
        "limit": 100,
    }
    rows = request("air-quality/history?" + urllib.parse.urlencode(params))["data"]
    rows = sorted(
        (r for r in rows if r["value"] is not None),
        key=lambda r: r["observed_at"],
        reverse=True,
    )
    if len(rows) >= 2 and rows[0]["value"] > rows[1]["value"]:
        candidate = pollutant, (rows[0]["value"] + rows[1]["value"]) / 2
        break
if candidate is None:
    raise SystemExit(
        "No genuine recent rising sample pair is available. No alert event was invented."
    )
pollutant, threshold = candidate
rule = request(
    "alerts",
    {
        "location_id": city["id"],
        "metric": pollutant,
        "threshold": threshold,
        "data_kind": "modelled_estimate",
        "channel": "in_app",
        "cooldown_minutes": 60,
        "enabled": True,
    },
)["data"]
evaluation = request("alerts/evaluate", {})["data"]
assert any(
    r["rule_id"] == rule["id"] and r["status"] == "triggered"
    for r in evaluation["rules"]
), evaluation
history = request("alerts/history")["data"]
assert len(history) == 1 and history[0]["rule_id"] == rule["id"]
evidence = history[0]["evidence"]
assert evidence["previous_value"] < threshold <= evidence["value"]
request("alerts/evaluate", {})
assert len(request("alerts/history")["data"]) == 1
result = {
    "status": "passed",
    "kind": "real_modelled_estimate_threshold_crossing",
    "metric": pollutant,
    "threshold": threshold,
    "previous_value": evidence["previous_value"],
    "value": evidence["value"],
    "sample_at": evidence["sample_at"],
    "persisted_events": 1,
    "duplicate_prevented": True,
    "delivery": "authenticated_in_app_history",
    "note": "Verification rule only; no guideline or health threshold is implied.",
}
(ROOT / "docs/verification/live_alert_evidence.json").write_text(
    json.dumps(result, indent=2), encoding="utf-8"
)
print(json.dumps(result))
