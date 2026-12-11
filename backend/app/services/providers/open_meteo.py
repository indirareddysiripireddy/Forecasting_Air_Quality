import math
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

from app.services.providers.normalization import normalize, parse_time
from app.services.providers.types import Batch, ProviderError, Sample

AIR_VARIABLES = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "carbon_monoxide": "co",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
}
WEATHER_VARIABLES = {
    "temperature_2m": "temperature",
    "relative_humidity_2m": "humidity",
    "wind_speed_10m": "wind_speed",
}


class HourlyResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    latitude: FiniteFloat = Field(ge=-90, le=90)
    longitude: FiniteFloat = Field(ge=-180, le=180)
    utc_offset_seconds: int
    hourly: dict
    hourly_units: dict


def validate_hourly(body, variables):
    try:
        data = HourlyResponse.model_validate(body)
        times = data.hourly["time"]
        if data.utc_offset_seconds != 0 or not isinstance(times, list) or not times:
            raise ValueError()
        stamps = [parse_time(v, assume_utc=True) for v in times]
        if any(a >= b for a, b in zip(stamps, stamps[1:])):
            raise ValueError()
        for variable in variables:
            if variable not in data.hourly or variable not in data.hourly_units:
                raise ValueError()
            if not isinstance(data.hourly[variable], list) or len(data.hourly[variable]) != len(
                times
            ):
                raise ValueError()
        return data
    except (ValidationError, KeyError, ValueError, TypeError, ProviderError):
        raise ProviderError(
            "INVALID_RESPONSE", "Open-Meteo returned invalid coordinates, time axis or arrays"
        ) from None


def parse_hourly(fetch, provider, variables, domain, *, archive=False, forecast_hours=72):
    data = validate_hourly(fetch.body, variables)
    metadata = {
        "latitude": data.latitude,
        "longitude": data.longitude,
        "product": "weather_reanalysis"
        if archive
        else "cams_global"
        if domain == "air_quality"
        else "weather_forecast",
        "issued_at_status": "not_supplied_by_endpoint",
        "hourly_values_are_aqi_windows": False,
        "forecast_horizon_reference": "retrieval_time_not_provider_issue_time",
    }
    batch = Batch(
        provider=provider,
        retrieved_at=fetch.retrieved_at,
        raw_payload=fetch.body,
        cache_hit=fetch.cache_hit,
        metadata=metadata,
    )
    for index, raw_time in enumerate(data.hourly["time"]):
        stamp = parse_time(raw_time, assume_utc=True)
        if not archive and stamp > fetch.retrieved_at + timedelta(hours=forecast_hours):
            continue
        for external, variable in variables.items():
            try:
                value, unit, flags = normalize(
                    variable, data.hourly[external][index], data.hourly_units[external]
                )
                kind = (
                    "modelled_estimate"
                    if archive or stamp <= fetch.retrieved_at
                    else "external_forecast"
                )
                batch.samples.append(
                    Sample(
                        variable=variable,
                        domain=domain,
                        kind=kind,
                        observed_at=stamp,
                        period_start=stamp,
                        period_end=stamp + timedelta(microseconds=1),
                        timestamp_semantics="instantaneous",
                        value=value,
                        unit=unit,
                        raw_unit=data.hourly_units[external],
                        latitude=data.latitude,
                        longitude=data.longitude,
                        flags=flags + ["model_output", "provider_hourly_sample_not_aqi_average"],
                        external_series_key=f"{metadata['product']}:{data.latitude}:{data.longitude}:{variable}",
                        metadata=metadata,
                    )
                )
            except ProviderError as exc:
                batch.rejections.append(
                    {"reason": exc.code, "variable": variable, "time": raw_time}
                )
    return batch


class OpenMeteoBase:
    def __init__(self, http):
        self.http = http

    def fetch(self, location, *, past_days=1, forecast_hours=72, start=None, end=None):
        if not 0 <= past_days <= 92 or not 1 <= forecast_hours <= 72:
            raise ProviderError("INVALID_RANGE", "Unsupported provider range")
        params = {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "hourly": ",".join(self.variables),
            "timezone": "GMT",
        }
        if self.domain == "air_quality":
            params["domains"] = "cams_global"
        else:
            params["wind_speed_unit"] = "ms"
        if start is not None or end is not None:
            if not start or not end or start > end or (end - start).days > 30:
                raise ProviderError(
                    "INVALID_RANGE",
                    "Historical requests require an ordered range of at most 31 days",
                )
            if not self.archive and start < datetime.now(UTC).date() - timedelta(days=92):
                raise ProviderError(
                    "HISTORY_UNSUPPORTED",
                    "This endpoint does not support history older than 92 days",
                )
            if self.archive and end > datetime.now(UTC).date() - timedelta(days=5):
                raise ProviderError(
                    "HISTORY_UNSUPPORTED", "Reanalysis requests must end at least five days ago"
                )
            params.update(start_date=start.isoformat(), end_date=end.isoformat())
        else:
            if self.archive:
                raise ProviderError("INVALID_RANGE", "Historical weather requires explicit dates")
            # Calendar-day request avoids provider-specific interactions between
            # past_days and forecast_hours shortening the actual future window.
            params.update(past_days=past_days, forecast_days=1 + math.ceil(forecast_hours / 24))

        def validate(body):
            data = validate_hourly(body, self.variables)
            if start and any(
                not start <= parse_time(t, assume_utc=True).date() <= end
                for t in data.hourly["time"]
            ):
                raise ProviderError(
                    "INVALID_RESPONSE", "Provider time axis is outside the requested date range"
                )

        result = self.http.get(self.code, self.url, params, validate=validate)
        return parse_hourly(
            result,
            self.code,
            self.variables,
            self.domain,
            archive=self.archive,
            forecast_hours=forecast_hours,
        )
