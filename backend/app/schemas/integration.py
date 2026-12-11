from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field, FiniteFloat, field_validator, model_validator

from app.schemas import PageQuery, Schema


class PreferenceUpdate(Schema):
    theme: Literal["light", "dark", "system"]
    timezone: str = Field(max_length=64)
    default_location_id: UUID | None = None

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value):
        try:
            ZoneInfo(value)
        except Exception:
            raise ValueError("Unknown IANA timezone") from None
        return value


class ProfileUpdate(Schema):
    display_name: str | None = Field(default=None, max_length=100)


class AlertWrite(Schema):
    location_id: UUID
    metric: Literal["aqi", "pm25", "pm10", "no2", "so2", "co", "o3"]
    threshold: FiniteFloat = Field(ge=0)
    data_kind: Literal["station_observation", "modelled_estimate"] = "station_observation"
    channel: Literal["in_app"] = "in_app"
    cooldown_minutes: int = Field(default=60, ge=15, le=10080)
    enabled: bool = True

    @model_validator(mode="after")
    def index_range(self):
        if self.metric == "aqi" and self.threshold > 500:
            raise ValueError("AQI threshold must be between 0 and 500")
        return self


class AlertHistoryQuery(PageQuery):
    rule_id: UUID | None = None


class AlertEventRead(Schema):
    id: UUID
    rule_id: UUID
    triggered_at: datetime
    evidence: dict
    delivery_status: str | None


class RuleEvaluation(Schema):
    rule_id: UUID
    status: Literal["triggered", "no_crossing", "waiting", "cooldown", "disabled", "duplicate"]
    reason: str | None = None
    event_id: UUID | None = None


class EvaluationBatch(Schema):
    evaluated_at: datetime
    rules: list[RuleEvaluation]


class RefreshBatch(Schema):
    location_id: UUID
    jobs: list[UUID]
    reused_recent_data: bool
    providers: list[str]


class PublicJobRead(Schema):
    id: UUID
    status: str
    last_error: str | None


class SystemStatus(Schema):
    database: Literal["reachable"]
    queued_jobs: int
    running_jobs: int
    failed_jobs: int
    checked_at: datetime


class TrainingRunRead(Schema):
    id: UUID
    algorithm: str
    status: str
    dataset_version_id: UUID
    started_at: datetime
    finished_at: datetime | None
