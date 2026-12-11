from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas import CurrentQuery, LocationCreate, PageQuery, Schema

ProviderCode = Literal[
    "open_meteo_air_quality", "open_meteo_weather", "open_meteo_weather_archive", "openaq", "cpcb"
]


class SearchQuery(Schema):
    q: str = Field(min_length=2, max_length=100)
    country: str = Field(default="IN", pattern="^(?:[A-Z]{2}|ALL)$")


class LocationCandidate(LocationCreate):
    provider_id: int
    attribution: str


class ResolveRequest(Schema):
    provider_id: int = Field(gt=0)


class IngestionRequest(Schema):
    location_id: UUID
    provider: ProviderCode
    past_days: int = Field(default=1, ge=0, le=92)
    forecast_hours: int = Field(default=72, ge=1, le=72)
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def valid_range(self):
        if (self.start is None) != (self.end is None):
            raise ValueError("Both historical dates are required")
        if self.start and (self.start > self.end or self.end - self.start > timedelta(days=30)):
            raise ValueError("Historical chunks must be ordered and at most 31 days inclusive")
        return self


class JobRead(Schema):
    id: UUID
    kind: str
    status: str
    created_at: datetime
    attempts: int
    last_error: str | None


class ProviderRead(Schema):
    code: str
    name: str
    source_url: str
    license_url: str | None
    attribution: str
    configured: bool
    capabilities: list[str]
    status: str
    latest_ingestion_at: datetime | None
    error_code: str | None


class ForecastQuery(Schema):
    location_id: UUID
    horizon_hours: int = Field(default=72, ge=1, le=72)
    pollutant: Literal[
        "pm25", "pm10", "co", "no2", "so2", "o3", "temperature", "humidity", "wind_speed"
    ] = "pm25"
    kind: Literal["external_forecast"] = "external_forecast"


class ExternalPoint(Schema):
    valid_at: datetime
    horizon_hours: int
    variable: str
    value: float | None
    unit: str
    quality_flags: list[str]


class ExternalForecastRead(Schema):
    id: UUID
    location_id: UUID
    kind: Literal["external_forecast"]
    issued_at: datetime | None
    retrieved_at: datetime
    available_at: datetime
    source_name: str
    attribution: str
    source_url: str
    source_metadata: dict | None
    points: list[ExternalPoint]
    aqi: None = None


class WeatherHistoryQuery(CurrentQuery, PageQuery):
    start: datetime
    end: datetime
    variable: Literal["temperature", "humidity", "wind_speed"]

    @model_validator(mode="after")
    def valid_range(self):
        if (
            not self.start.tzinfo
            or not self.end.tzinfo
            or self.start >= self.end
            or self.end - self.start > timedelta(days=366)
        ):
            raise ValueError("Use offset-aware times and a positive range of at most 366 days")
        return self


class MapConfig(Schema):
    tile_url: str
    attribution: str
    attribution_url: str
    usage_policy_url: str
    geocoding_provider: str
    tile_prefetch_allowed: bool = False


class GeoJSONCollection(Schema):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict]
    attribution: str
