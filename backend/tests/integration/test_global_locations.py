from types import SimpleNamespace

import pytest

from app.models import Location

pytestmark = pytest.mark.integration


def test_worldwide_scope_keeps_india_default_and_search_omits_country_filter(db, pg_client):
    db.add_all(
        [
            Location(name="EXPLICIT TEST INDIA", country_code="IN", latitude=20, longitude=77),
            Location(
                name="EXPLICIT TEST GLOBAL",
                country_code="GB",
                latitude=51.5,
                longitude=-0.1,
                timezone="Europe/London",
            ),
        ]
    )
    db.flush()
    default = pg_client.get("/api/v1/air-quality/locations").json()["data"]
    assert {r["country_code"] for r in default} == {"IN"}
    all_cities = pg_client.get("/api/v1/air-quality/locations", params={"country": "ALL"})
    assert all_cities.status_code == 200 and {
        r["country_code"] for r in all_cities.json()["data"]
    } == {"IN", "GB"}
    seen = []

    class HTTP:
        def get(self, source, url, params, **kwargs):
            seen.append(params)
            return SimpleNamespace(body={"results": []})

    pg_client.app.state.provider_http = HTTP()
    search = pg_client.get("/api/v1/locations/search", params={"q": "London", "country": "ALL"})
    assert search.status_code == 200 and "countryCode" not in seen[0]
