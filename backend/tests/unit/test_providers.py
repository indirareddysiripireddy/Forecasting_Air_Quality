"""Synthetic HTTP fixtures only. No fixture is used as production fallback data."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.services.providers.air_quality_service import AirQualityProvider
from app.services.providers.cpcb_service import CPCBProvider
from app.services.providers.geolocation_service import GeolocationProvider
from app.services.providers.http import MemoryHttpStore, ProviderHTTP
from app.services.providers.normalization import normalize
from app.services.providers.open_meteo import AIR_VARIABLES, WEATHER_VARIABLES
from app.services.providers.openaq_service import OpenAQProvider
from app.services.providers.types import ProviderError
from app.services.providers.weather_service import HistoricalWeatherProvider, WeatherProvider


class Clock:
    def __init__(self):
        self.now = datetime.now(UTC).replace(microsecond=0)

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def query_location():
    return SimpleNamespace(name="Synthetic City", latitude=28.6, longitude=77.2, country_code="IN")


def hourly_payload(clock, domain="air"):
    variables = AIR_VARIABLES if domain == "air" else WEATHER_VARIABLES
    stamp = clock().replace(minute=0, second=0)
    times = [
        stamp - timedelta(hours=1),
        stamp,
        stamp + timedelta(hours=1),
        stamp + timedelta(hours=2),
    ]
    units = (
        {k: "µg/m³" for k in variables}
        if domain == "air"
        else {"temperature_2m": "°C", "relative_humidity_2m": "%", "wind_speed_10m": "m/s"}
    )
    return {
        "latitude": 28.5,
        "longitude": 77.1,
        "utc_offset_seconds": 0,
        "hourly_units": {"time": "iso8601", **units},
        "hourly": {
            "time": [t.strftime("%Y-%m-%dT%H:%M") for t in times],
            **{k: [10.0, None, 20.0, 30.0] for k in variables},
        },
    }


def make_http(settings, clock, handler):
    return ProviderHTTP(
        settings,
        MemoryHttpStore(),
        transport=httpx.MockTransport(handler),
        sleep=clock.sleep,
        clock=clock,
    )


def test_live_and_forecast_kinds_co_conversion_cache(settings, clock, query_location):
    body = hourly_payload(clock)
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.params["domains"] == "cams_global"
        return httpx.Response(200, json=body)

    http = make_http(settings, clock, handler)
    try:
        first = AirQualityProvider(http).fetch(query_location)
        second = AirQualityProvider(http).fetch(query_location)
        assert len(calls) == 1 and second.cache_hit
        assert second.retrieved_at == first.retrieved_at
        assert {s.kind for s in first.samples} == {"modelled_estimate", "external_forecast"}
        assert not any(s.station for s in first.samples)
        co = [s for s in first.samples if s.variable == "co"]
        assert co[0].value == 0.01 and co[0].unit == "mg/m³"
        assert co[1].value is None and "missing_value" in co[1].flags
        assert first.samples[0].latitude == 28.5
        assert first.issued_at is None
    finally:
        http.close()


@pytest.mark.parametrize(
    "mutation",
    [
        "short_array",
        "bad_time",
        "duplicate_time",
        "bad_coords",
        "wrong_timezone",
        "missing_unit",
        "not_object",
    ],
)
def test_invalid_open_meteo_schema(settings, clock, query_location, mutation):
    body = hourly_payload(clock)
    if mutation == "short_array":
        body["hourly"]["pm10"] = []
    if mutation == "bad_time":
        body["hourly"]["time"][0] = "bad"
    if mutation == "duplicate_time":
        body["hourly"]["time"][1] = body["hourly"]["time"][0]
    if mutation == "bad_coords":
        body["latitude"] = 91
    if mutation == "wrong_timezone":
        body["utc_offset_seconds"] = 19800
    if mutation == "missing_unit":
        del body["hourly_units"]["pm10"]
    if mutation == "not_object":
        body = []
    http = make_http(settings, clock, lambda r: httpx.Response(200, json=body))
    with pytest.raises(ProviderError) as exc:
        AirQualityProvider(http).fetch(query_location)
    assert exc.value.code == "INVALID_RESPONSE"
    assert not http.store.cache
    http.close()


def test_invalid_values_quarantined_without_spike_clipping(settings, clock, query_location):
    body = hourly_payload(clock)
    body["hourly"]["pm10"] = [-1, "bad", float("9999"), True]
    http = make_http(settings, clock, lambda r: httpx.Response(200, json=body))
    batch = AirQualityProvider(http).fetch(query_location)
    assert len(batch.rejections) == 3
    assert any(s.variable == "pm10" and s.value == 9999 for s in batch.samples)
    http.close()


@pytest.mark.parametrize(
    "variable,value,unit,expected",
    [
        ("co", 1000, "μg/m³", 1),
        ("pm25", 0.01, "mg/m3", 10),
        ("wind_speed", 36, "km/h", 10),
        ("temperature", -5, "°C", -5),
    ],
)
def test_normalization(variable, value, unit, expected):
    assert normalize(variable, value, unit)[0] == expected


@pytest.mark.parametrize(
    "variable,value,unit",
    [
        ("co", 1, "ppm"),
        ("humidity", 101, "%"),
        ("pm25", float("nan"), "µg/m³"),
        ("pm25", float("inf"), "µg/m³"),
        ("temperature", 20, "µg/m³"),
    ],
)
def test_invalid_or_assumption_dependent_units(variable, value, unit):
    with pytest.raises(ProviderError):
        normalize(variable, value, unit)


def test_weather_and_reanalysis(settings, clock, query_location):
    http = make_http(
        settings, clock, lambda r: httpx.Response(200, json=hourly_payload(clock, "weather"))
    )
    weather = WeatherProvider(http).fetch(query_location)
    assert {s.variable for s in weather.samples} == {"temperature", "humidity", "wind_speed"}
    with pytest.raises(ProviderError):
        HistoricalWeatherProvider(http).fetch(query_location)
    from datetime import date

    archive_body = hourly_payload(clock, "weather")
    archive_body["hourly"]["time"] = [f"2020-01-01T{hour:02}:00" for hour in range(4)]
    http.client.close()
    http = make_http(settings, clock, lambda r: httpx.Response(200, json=archive_body))

    old = HistoricalWeatherProvider(http).fetch(
        query_location, start=date(2020, 1, 1), end=date(2020, 1, 2)
    )
    assert {s.kind for s in old.samples} == {"modelled_estimate"}
    http.close()


def test_retries_timeouts_and_cache_expiry(settings, clock):
    count = []

    def handler(request):
        count.append(1)
        if len(count) == 1:
            raise httpx.ReadTimeout("synthetic timeout")
        if len(count) == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"test_only": True})

    http = make_http(settings, clock, handler)
    result = http.get("test", "https://example.invalid")
    assert len(count) == 3 and not result.cache_hit
    assert http.get("test", "https://example.invalid").cache_hit
    clock.sleep(settings.provider_cache_seconds + 1)
    assert not http.get("test", "https://example.invalid").cache_hit
    assert len(count) == 4
    http.close()


def test_long_retry_after_never_retries_early(settings, clock):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "120"})

    http = make_http(settings, clock, handler)
    with pytest.raises(ProviderError) as exc:
        http.get("test", "https://example.invalid")
    assert exc.value.code == "PROVIDER_RATE_LIMITED" and exc.value.retry_after == 120
    with pytest.raises(ProviderError) as exc:
        http.get("test", "https://example.invalid")
    assert exc.value.code == "PROVIDER_COOLDOWN" and len(calls) == 1
    http.close()


@pytest.mark.parametrize(
    "status,code",
    [
        (401, "PROVIDER_AUTH_REQUIRED"),
        (403, "PROVIDER_AUTH_REQUIRED"),
        (404, "PROVIDER_HTTP_REJECTED"),
        (302, "PROVIDER_HTTP_REJECTED"),
    ],
)
def test_non_retryable_http_failures(settings, clock, status, code):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(status)

    http = make_http(settings, clock, handler)
    with pytest.raises(ProviderError) as exc:
        http.get("test", "https://example.invalid")
    assert exc.value.code == code and len(calls) == 1
    assert not http.store.cache
    http.close()


def test_malformed_json(settings, clock):
    http = make_http(settings, clock, lambda r: httpx.Response(200, content=b"not json"))
    with pytest.raises(ProviderError) as exc:
        http.get("test", "https://example.invalid")
    assert exc.value.code == "INVALID_RESPONSE" and not http.store.cache
    http.close()


def test_nonstandard_json_numeric_constants_rejected(settings, clock):
    http = make_http(settings, clock, lambda r: httpx.Response(200, content=b'{"value":NaN}'))
    with pytest.raises(ProviderError) as error:
        http.get("test", "https://example.invalid/nan")
    assert error.value.code == "INVALID_RESPONSE" and not http.store.cache
    http.close()


def test_short_retry_after_retries_after_wait(settings, clock):
    stamps = []

    def handler(request):
        stamps.append(clock())
        return (
            httpx.Response(429, headers={"Retry-After": "2"})
            if len(stamps) == 1
            else httpx.Response(200, json={})
        )

    http = make_http(settings, clock, handler)
    assert http.get("test", "https://example.invalid/limit").body == {}
    assert (stamps[1] - stamps[0]).total_seconds() >= 2
    http.close()


def openaq_fixture(clock, unit="µg/m³"):
    last = clock() - timedelta(hours=1)
    station = {
        "id": 123,
        "name": "SYNTHETIC TEST STATION",
        "coordinates": {"latitude": 28.6, "longitude": 77.2},
        "isMobile": False,
        "licenses": [{"name": "test-only"}],
        "owner": {"name": "test owner"},
        "sensors": [{"id": 456, "parameter": {"name": "pm25", "units": unit}}],
    }
    row = {
        "value": 10,
        "parameter": {"name": "pm25", "units": unit},
        "period": {
            "datetimeFrom": {"utc": (last - timedelta(hours=1)).isoformat()},
            "datetimeTo": {"utc": last.isoformat()},
        },
        "coverage": {"percentComplete": 75},
    }
    return {"results": [station]}, {"results": [row]}


def test_openaq_requires_key_and_preserves_observations(settings, clock, query_location):
    discovery, measurements = openaq_fixture(clock)
    calls = []

    def handler(request):
        calls.append(request)
        assert request.headers["X-API-Key"] == "synthetic-test-key"
        return httpx.Response(
            200, json=discovery if request.url.path.endswith("/locations") else measurements
        )

    http = make_http(settings, clock, handler)
    with pytest.raises(ProviderError):
        OpenAQProvider(http, settings).fetch(query_location)
    assert not calls
    keyed = settings.model_copy(update={"openaq_api_key": SecretStr("synthetic-test-key")})
    batch = OpenAQProvider(http, keyed).fetch(query_location)
    assert len(batch.samples) == 1 and batch.samples[0].kind == "station_observation"
    assert batch.samples[0].station.external_id == "123"
    assert "incomplete_provider_coverage" in batch.samples[0].flags
    assert batch.samples[0].metadata["station"]["licenses"]
    http.close()


def test_openaq_rejects_unsupported_units(settings, clock, query_location):
    discovery, measurements = openaq_fixture(clock, "ppm")
    http = make_http(
        settings,
        clock,
        lambda r: httpx.Response(
            200, json=discovery if r.url.path.endswith("/locations") else measurements
        ),
    )
    keyed = settings.model_copy(update={"openaq_api_key": SecretStr("synthetic-test-key")})
    batch = OpenAQProvider(http, keyed).fetch(query_location)
    assert not batch.samples and batch.rejections[0]["reason"] == "UNKNOWN_UNIT"
    http.close()


def test_cpcb_requires_verified_manifest(settings, query_location):
    with pytest.raises(ProviderError) as exc:
        CPCBProvider(None, settings).fetch(query_location)
    assert exc.value.code == "CPCB_METADATA_REQUIRED"


def test_cpcb_official_csv_mapping_and_missing_value(settings, query_location, tmp_path):
    manifest = {
        "source_url": "https://cpcb.gov.in/official-test-fixture.csv",
        "license_url": "https://www.data.gov.in/government-open-data-license-india",
        "rights_verified": True,
        "value_semantics": "concentration",
        "units": {"pm25": "µg/m³"},
        "timezone": "Asia/Kolkata",
        "averaging_hours": 1,
    }
    metadata = tmp_path / "manifest.json"
    metadata.write_text(json.dumps(manifest))
    dataset = tmp_path / "test.csv"
    dataset.write_text(
        "city,station_id,station_name,latitude,longitude,pollutant,value,observed_at\nSynthetic City,test-only,SYNTHETIC,28.6,77.2,pm25,NA,2025-01-01T12:00:00+05:30\n",
        encoding="utf-8",
    )
    configured = settings.model_copy(
        update={"cpcb_manifest_path": str(metadata), "cpcb_dataset_path": str(dataset)}
    )
    batch = CPCBProvider(None, configured).fetch(query_location)
    assert len(batch.samples) == 1 and batch.samples[0].value is None
    assert batch.samples[0].observed_at.hour == 6 and batch.samples[0].observed_at.minute == 30
    manifest["value_semantics"] = "pollutant_subindex"
    metadata.write_text(json.dumps(manifest))
    with pytest.raises(ProviderError):
        CPCBProvider(None, configured).fetch(query_location)


def test_geocoding_empty_and_invalid(settings, clock):
    http = make_http(settings, clock, lambda r: httpx.Response(200, json={"results": []}))
    assert GeolocationProvider(http).search("no-such-test-place") == []
    with pytest.raises(ProviderError):
        GeolocationProvider(http).candidate({"id": 123})
    http.close()
