import math
from datetime import UTC, datetime, timedelta

from pydantic import ValidationError

from app.services.providers.normalization import CANONICAL, normalize, parse_time
from app.services.providers.types import Batch, ProviderError, Sample, StationIdentity


def validate_results(body):
    if not isinstance(body, dict) or not isinstance(body.get("results"), list):
        raise ProviderError("INVALID_RESPONSE", "OpenAQ response must contain a results array")


def distance_km(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    delta = (
        math.sin((b - a) / 2) ** 2
        + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371 * 2 * math.asin(min(1, math.sqrt(delta)))


class OpenAQProvider:
    code = "openaq"
    base_url = "https://api.openaq.org/v3"

    def __init__(self, http, settings):
        self.http, self.settings = http, settings

    def fetch(self, location, *, past_days=1, forecast_hours=72, start=None, end=None, **kwargs):
        key = self.settings.openaq_api_key.get_secret_value()
        if not key:
            raise ProviderError("PROVIDER_NOT_CONFIGURED", "OpenAQ requires a configured API key")
        headers = {"X-API-Key": key}
        now = datetime.now(UTC)
        beginning = (
            datetime.combine(start, datetime.min.time(), tzinfo=UTC)
            if start
            else now - timedelta(days=max(1, past_days))
        )
        ending = (
            datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
            if end
            else now
        )
        if beginning >= ending or ending - beginning > timedelta(days=31):
            raise ProviderError("INVALID_RANGE", "OpenAQ backfill chunks must be at most 31 days")
        discovery = self.http.get(
            self.code,
            self.base_url + "/locations",
            {
                "coordinates": f"{location.latitude},{location.longitude}",
                "radius": 25000,
                "limit": 10,
            },
            headers=headers,
            validate=validate_results,
        )
        batch = Batch(
            provider=self.code,
            retrieved_at=discovery.retrieved_at,
            raw_payload={"locations": discovery.body, "measurements": []},
            cache_hit=discovery.cache_hit,
        )
        stations = discovery.body["results"]
        if len(stations) > 3:
            batch.rejections.append({"reason": "DISCOVERY_TRUNCATED", "limit": 3})
        for station_data in stations[:3]:
            if not isinstance(station_data, dict):
                batch.rejections.append({"reason": "INVALID_STATION"})
                continue
            try:
                if station_data.get("isMobile"):
                    raise ProviderError(
                        "MOBILE_STATION_UNSUPPORTED", "Mobile sources are not stationary monitors"
                    )
                coords = station_data["coordinates"]
                station = StationIdentity(
                    external_id=str(station_data["id"]),
                    name=station_data["name"],
                    latitude=coords["latitude"],
                    longitude=coords["longitude"],
                    operator=(station_data.get("owner") or {}).get("name"),
                    metadata={
                        k: station_data.get(k)
                        for k in (
                            "licenses",
                            "owner",
                            "provider",
                            "instruments",
                            "timezone",
                            "isMonitor",
                        )
                    },
                )
                if (
                    distance_km(
                        location.latitude, location.longitude, station.latitude, station.longitude
                    )
                    > 25.5
                ):
                    raise ProviderError(
                        "STATION_OUTSIDE_QUERY",
                        "Provider returned a station outside the requested radius",
                    )
                sensors = station_data.get("sensors")
                if not isinstance(sensors, list):
                    raise ProviderError("INVALID_STATION", "Station has no valid sensor metadata")
            except (KeyError, TypeError, ValidationError, ProviderError) as exc:
                batch.rejections.append(
                    {
                        "reason": getattr(exc, "code", "INVALID_STATION"),
                        "station_id": station_data.get("id"),
                    }
                )
                continue
            if len(sensors) > 8:
                batch.rejections.append(
                    {"reason": "SENSOR_LIST_TRUNCATED", "station_id": station.external_id}
                )
            for sensor in sensors[:8]:
                if not isinstance(sensor, dict):
                    batch.rejections.append(
                        {"reason": "INVALID_SENSOR", "station_id": station.external_id}
                    )
                    continue
                parameter = sensor.get("parameter") or {}
                if not isinstance(parameter, dict):
                    batch.rejections.append(
                        {"reason": "INVALID_SENSOR_PARAMETER", "sensor_id": sensor.get("id")}
                    )
                    continue
                variable = parameter.get("name")
                if variable not in CANONICAL or variable in {
                    "temperature",
                    "humidity",
                    "wind_speed",
                }:
                    continue
                try:
                    sensor_id = int(sensor["id"])
                    if sensor_id <= 0:
                        raise ValueError()
                    for page in range(1, 6):
                        fetched = self.http.get(
                            self.code,
                            self.base_url + f"/sensors/{sensor_id}/hours",
                            {
                                "datetime_from": beginning.isoformat(),
                                "datetime_to": ending.isoformat(),
                                "limit": 1000,
                                "page": page,
                            },
                            headers=headers,
                            validate=validate_results,
                        )
                        batch.raw_payload["measurements"].append(
                            {
                                "sensor_id": sensor_id,
                                "retrieved_at": fetched.retrieved_at.isoformat(),
                                "response": fetched.body,
                            }
                        )
                        batch.retrieved_at = max(batch.retrieved_at, fetched.retrieved_at)
                        batch.cache_hit = batch.cache_hit and fetched.cache_hit
                        for index, row in enumerate(fetched.body["results"]):
                            try:
                                p = row["parameter"]
                                if p["name"] != variable:
                                    raise ProviderError(
                                        "VARIABLE_MISMATCH", "Sensor variable changed unexpectedly"
                                    )
                                value, unit, flags = normalize(
                                    variable, row.get("value"), p["units"]
                                )
                                period = row["period"]
                                first, last = (
                                    parse_time(period["datetimeFrom"]["utc"]),
                                    parse_time(period["datetimeTo"]["utc"]),
                                )
                                if last > fetched.retrieved_at:
                                    raise ProviderError(
                                        "INVALID_TIMESTAMP",
                                        "A station observation cannot be in the future",
                                    )
                                if not beginning <= last <= ending:
                                    continue
                                flag_info = row.get("flagInfo") or {}
                                coverage = row.get("coverage") or {}
                                if not isinstance(flag_info, dict) or not isinstance(
                                    coverage, dict
                                ):
                                    raise ProviderError(
                                        "INVALID_MEASUREMENT",
                                        "Provider quality metadata must be an object",
                                    )
                                if flag_info.get("hasFlags"):
                                    flags.append("provider_flagged")
                                if coverage.get("percentComplete", 100) < 100:
                                    flags.append("incomplete_provider_coverage")
                                batch.samples.append(
                                    Sample(
                                        variable=variable,
                                        domain="air_quality",
                                        kind="station_observation",
                                        observed_at=last,
                                        retrieved_at=fetched.retrieved_at,
                                        period_start=first,
                                        period_end=last,
                                        timestamp_semantics="interval_average",
                                        value=value,
                                        unit=unit,
                                        raw_unit=p["units"],
                                        latitude=station.latitude,
                                        longitude=station.longitude,
                                        station=station,
                                        external_series_key=f"sensor:{sensor_id}",
                                        flags=flags,
                                        metadata={
                                            "coverage": coverage,
                                            "station": station.metadata,
                                            "upstream_parameter": p,
                                            "provider_flag_info": row.get("flagInfo"),
                                        },
                                    )
                                )
                            except (KeyError, TypeError, ValidationError, ProviderError) as exc:
                                batch.rejections.append(
                                    {
                                        "reason": getattr(exc, "code", "INVALID_MEASUREMENT"),
                                        "sensor_id": sensor_id,
                                        "page": page,
                                        "row": index,
                                    }
                                )
                        if len(fetched.body["results"]) < 1000:
                            break
                        if page == 5:
                            batch.rejections.append(
                                {"reason": "PAGINATION_TRUNCATED", "sensor_id": sensor_id}
                            )
                except (KeyError, ValueError, ProviderError) as exc:
                    batch.rejections.append(
                        {
                            "reason": getattr(exc, "code", "INVALID_SENSOR"),
                            "sensor_id": sensor.get("id"),
                        }
                    )
        return batch
