from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, FiniteFloat, field_validator

from app.schemas import PageQuery, Pollutant, Schema


class MLForecastQuery(Schema):
    location_id: UUID
    pollutant: Pollutant = "pm25"
    horizon_hours: int = Field(default=24, ge=1, le=72)
    experimental: bool = False
    model_version: str | None = Field(default=None, max_length=100)


class PredictionRequest(Schema):
    location_id: UUID
    targets: list[Pollutant] = Field(
        default_factory=lambda: ["pm25", "pm10"], min_length=1, max_length=3
    )
    horizons: list[int] = Field(
        default_factory=lambda: [1, 6, 12, 24, 48, 72], min_length=1, max_length=12
    )
    experimental: bool = False

    @field_validator("horizons")
    @classmethod
    def valid_horizons(cls, value):
        if len(set(value)) != len(value) or any(not 1 <= v <= 72 for v in value):
            raise ValueError("Use unique lead hours between 1 and 72")
        return sorted(value)


class PredictionRead(Schema):
    status: Literal["available"]
    kind: Literal["ml_prediction"]
    forecast_run_id: UUID
    forecast_record_id: UUID
    location_id: UUID
    model_version: str
    algorithm: str
    issued_at: datetime
    origin_at: datetime
    lead_reference: Literal["hourly_grid_origin"] = "hourly_grid_origin"
    feature_cutoff_at: datetime
    valid_at: datetime
    horizon_hours: int
    pollutant: str
    value: FiniteFloat
    unit: str
    training_target_kind: str
    evaluation_mode: str
    experimental: bool
    quality_flags: list[str]
    missing_features: list[str]
    aqi: dict
    cached: bool
    limitations: list[str]


class PredictionBatchRead(Schema):
    predictions: list[PredictionRead]
    unavailable: list[dict]
    aqi: list[dict]
    resolution: Literal["evaluated_lead_hours_only"] = "evaluated_lead_hours_only"


class TrainingRequest(Schema):
    dataset_version_id: UUID
    targets: list[Pollutant] = Field(
        default_factory=lambda: ["pm25", "pm10"], min_length=1, max_length=3
    )
    horizons: list[int] = Field(
        default_factory=lambda: [1, 6, 12, 24, 48, 72], min_length=1, max_length=72
    )
    mode: Literal["strict", "retrospective_research"] = "strict"

    @field_validator("horizons")
    @classmethod
    def valid_horizons(cls, value):
        return PredictionRequest.valid_horizons(value)


class MetricsQuery(PageQuery):
    model_version: str | None = None
    target: Pollutant | None = None
    horizon_hours: int | None = Field(default=None, ge=1, le=72)
    dataset_version_id: UUID | None = None
    split: Literal["train", "validation", "test"] = "test"


class EvaluationRead(Schema):
    id: UUID
    model_version: str
    dataset_version_id: UUID
    target: str
    target_kind: str | None
    evaluation_mode: str | None
    split: str
    horizon_hours: int
    metric: str
    value: FiniteFloat | None
    undefined_reason: str | None
    n_samples: int
    unit: str


class BacktestQuery(Schema):
    offset: int = Field(default=0, ge=0, le=1000000)
    limit: int = Field(default=100, ge=1, le=500)


class BacktestRead(Schema):
    kind: Literal["heldout_backtest"] = "heldout_backtest"
    model_version: str
    target_kind: str
    mode: str
    points: list[dict]
    next_offset: int | None


class ModelStatusRequest(Schema):
    status: Literal["active", "retired"]
