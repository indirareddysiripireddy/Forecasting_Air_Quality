from datetime import datetime, timedelta
from typing import Generic, Literal, TypeVar
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    FiniteFloat,
    SecretStr,
    field_validator,
    model_validator,
)

Pollutant = Literal["pm25", "pm10", "no2", "so2", "co", "o3", "nh3", "pb"]
ObservationKind = Literal["station_observation", "modelled_estimate"]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class Meta(Schema):
    request_id: str
    generated_at: datetime
    status: Literal["available", "empty", "unavailable", "partial", "stale"] = "available"
    next_cursor: str | None = None
    warnings: list[str] = Field(default_factory=list)


T = TypeVar("T")


class Envelope(Schema, Generic[T]):
    data: T
    meta: Meta


class ErrorDetail(Schema):
    field: str
    message: str


class ErrorBody(Schema):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorEnvelope(Schema):
    error: ErrorBody
    request_id: str


class PageQuery(Schema):
    limit: int = Field(default=50, ge=1, le=200)
    cursor: str | None = Field(default=None, max_length=2048)


class LocationQuery(PageQuery):
    q: str | None = Field(default=None, min_length=2, max_length=100)
    country: str = Field(default="IN", pattern="^(?:[A-Z]{2}|ALL)$")


class StationQuery(PageQuery):
    location_id: UUID
    source_id: UUID | None = None


class CurrentQuery(Schema):
    location_id: UUID
    station_id: UUID | None = None
    source_kind: ObservationKind = "station_observation"
    standard: Literal["CPCB_NAQI"] = "CPCB_NAQI"


class HistoryQuery(CurrentQuery, PageQuery):
    start: AwareDatetime
    end: AwareDatetime
    pollutant: Pollutant
    interval: Literal["hour"] = "hour"

    @model_validator(mode="after")
    def valid_range(self):
        if self.start >= self.end or self.end - self.start > timedelta(days=366):
            raise ValueError("Use a positive date range of at most 366 days")
        return self


class ModelQuery(PageQuery):
    target: Pollutant | None = None
    horizon_hours: int | None = Field(default=None, ge=1, le=72)


class LocationCreate(Schema):
    name: str = Field(min_length=1, max_length=200)
    country_code: str = Field(pattern="^[A-Z]{2}$")
    region: str | None = Field(default=None, max_length=200)
    latitude: FiniteFloat = Field(ge=-90, le=90)
    longitude: FiniteFloat = Field(ge=-180, le=180)
    timezone: str = "Asia/Kolkata"
    geocoder_ref: str | None = None

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value):
        try:
            ZoneInfo(value)
        except Exception:
            raise ValueError("Unknown IANA timezone") from None
        return value


class LocationRead(LocationCreate):
    id: UUID


class StationRead(Schema):
    id: UUID
    source_id: UUID
    external_id: str
    location_id: UUID
    name: str
    operator: str | None
    latitude: FiniteFloat
    longitude: FiniteFloat
    active: bool


class Provenance(Schema):
    source_id: UUID
    source_name: str
    source_url: str
    attribution: str
    license_url: str | None
    kind: ObservationKind
    station_id: UUID | None
    spatial_support: Literal["station", "grid"]
    coordinates: dict[str, float]
    grid_metadata: dict | None
    issued_at: datetime | None = None
    retrieved_at: datetime
    model_version: str | None = None


class MeasurementRead(Schema):
    id: UUID
    variable: str
    value: FiniteFloat | None
    unit: str
    raw_unit: str
    period_start: datetime
    period_end: datetime
    observed_at: datetime
    timestamp_semantics: str
    revision: int
    quality_flags: list[str]
    provenance: Provenance
    status: Literal["available", "stale", "missing", "rejected"]
    reason: str | None


class CurrentRead(Schema):
    location: LocationRead
    measurements: list[MeasurementRead]
    weather: list[MeasurementRead]
    aqi: None = None
    freshness: dict[str, int | str | None]


class ModelRead(Schema):
    id: UUID
    version: str
    training_run_id: UUID
    location_id: UUID | None
    target: str
    horizon_hours: int
    feature_schema_version: str
    status: str
    dataset_version_id: UUID
    algorithm: str
    training_started_at: datetime
    training_finished_at: datetime | None
    training_target_kind: str | None = None
    evaluation_mode: str | None = None
    production_eligible: bool = False
    selected_on_validation: bool = False


class MetricRead(Schema):
    id: UUID
    model_version_id: UUID
    split: str
    horizon_hours: int
    metric: str
    value: FiniteFloat | None
    undefined_reason: str | None
    n_samples: int
    unit: str


class AlertRead(Schema):
    id: UUID
    location_id: UUID
    metric: str
    threshold: FiniteFloat
    unit: str
    standard_id: UUID | None
    data_kind: str
    channel: str
    cooldown_minutes: int
    enabled: bool


class UserRead(Schema):
    id: UUID
    email: EmailStr
    display_name: str | None
    role: str
    active: bool


class RegisterRequest(Schema):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)


class LoginRequest(Schema):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class TokenRead(Schema):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int


class HealthRead(Schema):
    status: Literal["alive", "ready"]
    database: Literal["reachable"] | None = None


class UserPreferenceRead(Schema):
    user_id: UUID
    timezone: str
    theme: str
    default_location_id: UUID | None
    aqi_standard_id: UUID | None


class ForecastRead(Schema):
    id: UUID
    run_id: UUID
    pollutant_or_weather_code: str
    valid_at: datetime
    horizon_hours: int
    value: FiniteFloat | None
    unit: str
    lower_bound: FiniteFloat | None
    upper_bound: FiniteFloat | None


class IngestionRead(Schema):
    id: UUID
    source_id: UUID
    started_at: datetime
    finished_at: datetime | None
    status: str
    read_count: int
    accepted_count: int
    rejected_count: int
    error_code: str | None
    location_id: UUID | None
    duplicate_count: int
    details: dict | None


class AuditRead(Schema):
    id: UUID
    actor_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID | None
    request_id: str
    occurred_at: datetime
    redacted_details: dict
