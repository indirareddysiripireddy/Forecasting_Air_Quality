"""Export public API contracts without querying or seeding the database."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import create_app  # noqa: E402

app = create_app()
destination = ROOT / "frontend" / "src" / "lib" / "generated" / "openapi.json"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
app.state.provider_http.close()
app.state.engine.dispose()
print("Exported public OpenAPI schema")
