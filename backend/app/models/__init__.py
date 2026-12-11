"""Relational domain model. PostgreSQL is the only supported runtime database."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, MutableRecord, Record


def fk(target, **kwargs):
    return mapped_column(ForeignKey(target, **kwargs), index=True)


def timestamp(**kwargs):
    return mapped_column(DateTime(timezone=True), **kwargs)


class User(MutableRecord, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(16), default="member", server_default="member")
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    email_verified_at: Mapped[datetime | None] = timestamp()
    preferences: Mapped["UserPreference | None"] = relationship(back_populates="user")
    alerts: Mapped[list["AlertRule"]] = relationship(back_populates="user")
    __table_args__ = (
        CheckConstraint("role IN ('member','admin')", name="role"),
        CheckConstraint("email = lower(email)", name="normalized_email"),
    )


class AuthSession(Record, Base):
    __tablename__ = "auth_sessions"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[datetime] = timestamp()
    revoked_at: Mapped[datetime | None] = timestamp()


class Location(MutableRecord, Base):
    __tablename__ = "locations"
    name: Mapped[str] = mapped_column(String(200), index=True)
    country_code: Mapped[str] = mapped_column(String(2), index=True)
    region: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    geocoder_ref: Mapped[str | None] = mapped_column(String(255))
    stations: Mapped[list["MonitoringStation"]] = relationship(back_populates="location")
    __table_args__ = (
        UniqueConstraint("geocoder_ref"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude"),
        CheckConstraint("country_code ~ '^[A-Z]{2}$'", name="country_code"),
    )


class AQIStandard(Record, Base):
    __tablename__ = "aqi_standards"
    code: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(40))
    authority_url: Mapped[str] = mapped_column(Text)
    rules_checksum: Mapped[str] = mapped_column(String(64))
    configuration: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("code", "version"),)


class UserPreference(MutableRecord, Base):
    __tablename__ = "user_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    theme: Mapped[str] = mapped_column(String(16), default="system")
    default_location_id: Mapped[uuid.UUID | None] = fk("locations.id")
    aqi_standard_id: Mapped[uuid.UUID | None] = fk("aqi_standards.id")
    user: Mapped[User] = relationship(back_populates="preferences")
    __table_args__ = (CheckConstraint("theme IN ('light','dark','system')", name="theme"),)


class SavedLocation(Base):
    __tablename__ = "saved_locations"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("locations.id"), primary_key=True)
    label: Mapped[str | None] = mapped_column(String(100))


class DataSource(MutableRecord, Base):
    __tablename__ = "data_sources"
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(Text)
    license_url: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    config_reference: Mapped[str | None] = mapped_column(String(255))


class MonitoringStation(MutableRecord, Base):
    __tablename__ = "monitoring_stations"
    source_id: Mapped[uuid.UUID] = fk("data_sources.id")
    external_id: Mapped[str] = mapped_column(String(255))
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    name: Mapped[str] = mapped_column(String(200))
    operator: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    location: Mapped[Location] = relationship(back_populates="stations")
    source: Mapped[DataSource] = relationship()
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        UniqueConstraint("id", "source_id", "location_id"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude"),
    )


POLLUTANT_UNITS = "((variable_code IN ('pm25','pm10','no2','so2','o3','nh3','pb') AND canonical_unit = 'µg/m³') OR (variable_code='co' AND canonical_unit='mg/m³'))"
WEATHER_UNITS = "((variable_code='temperature' AND canonical_unit='°C') OR (variable_code='humidity' AND canonical_unit='%') OR (variable_code='wind_speed' AND canonical_unit='m/s'))"


class Series(Record, Base):
    __tablename__ = "series"
    source_id: Mapped[uuid.UUID] = fk("data_sources.id")
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    station_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    external_key: Mapped[str] = mapped_column(String(255))
    variable_code: Mapped[str] = mapped_column(String(32))
    canonical_unit: Mapped[str] = mapped_column(String(24))
    domain: Mapped[str] = mapped_column(String(16))
    data_kind: Mapped[str] = mapped_column(String(32))
    spatial_support: Mapped[str] = mapped_column(String(16))
    grid_metadata: Mapped[dict | None] = mapped_column(JSONB)
    source: Mapped[DataSource] = relationship()
    location: Mapped[Location] = relationship()
    station: Mapped[MonitoringStation | None] = relationship(
        foreign_keys=[station_id, source_id, location_id], overlaps="source,location"
    )
    __table_args__ = (
        UniqueConstraint("source_id", "external_key"),
        UniqueConstraint("id", "domain"),
        ForeignKeyConstraint(
            ["station_id", "source_id", "location_id"],
            [
                "monitoring_stations.id",
                "monitoring_stations.source_id",
                "monitoring_stations.location_id",
            ],
        ),
        CheckConstraint(
            "(data_kind='station_observation' AND spatial_support='station' AND station_id IS NOT NULL) OR (data_kind='modelled_estimate' AND spatial_support='grid' AND station_id IS NULL)",
            name="support_kind",
        ),
        CheckConstraint(
            f"(domain='air_quality' AND {POLLUTANT_UNITS}) OR (domain='weather' AND {WEATHER_UNITS})",
            name="variable_unit",
        ),
    )


class Job(MutableRecord, Base):
    __tablename__ = "jobs"
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    run_after: Mapped[datetime] = timestamp()
    lease_until: Mapped[datetime | None] = timestamp()
    worker_id: Mapped[str | None] = mapped_column(String(100))
    heartbeat_at: Mapped[datetime | None] = timestamp()
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int] = mapped_column(default=3)
    last_error: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        Index("ix_jobs_status_run_after", "status", "run_after"),
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed','dead_letter')", name="status"
        ),
        CheckConstraint("attempts >= 0 AND max_attempts > 0", name="attempts"),
    )


class IngestionRun(Record, Base):
    __tablename__ = "ingestion_runs"
    source_id: Mapped[uuid.UUID] = fk("data_sources.id")
    job_id: Mapped[uuid.UUID | None] = fk("jobs.id")
    started_at: Mapped[datetime] = timestamp()
    finished_at: Mapped[datetime | None] = timestamp()
    status: Mapped[str] = mapped_column(String(16))
    read_count: Mapped[int] = mapped_column(default=0)
    accepted_count: Mapped[int] = mapped_column(default=0)
    rejected_count: Mapped[int] = mapped_column(default=0)
    error_code: Mapped[str | None] = mapped_column(String(64))
    location_id: Mapped[uuid.UUID | None] = fk("locations.id")
    duplicate_count: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    details: Mapped[dict | None] = mapped_column(JSONB)
    __table_args__ = (
        Index("ix_ingestion_source_started", "source_id", "started_at"),
        CheckConstraint("status IN ('running','succeeded','partial','failed')", name="status"),
        CheckConstraint(
            "read_count >= 0 AND accepted_count >= 0 AND rejected_count >= 0", name="counts"
        ),
    )


class SourcePayload(Record, Base):
    __tablename__ = "source_payloads"
    ingestion_run_id: Mapped[uuid.UUID] = fk("ingestion_runs.id")
    content_hash: Mapped[str] = mapped_column(String(64))
    storage_uri: Mapped[str] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = timestamp()
    source_issued_at: Mapped[datetime | None] = timestamp()
    raw_payload: Mapped[dict | list | None] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("ingestion_run_id", "content_hash"),)


class Observation:
    series_id: Mapped[uuid.UUID] = mapped_column(index=True)
    payload_id: Mapped[uuid.UUID] = fk("source_payloads.id")
    period_start: Mapped[datetime] = timestamp()
    period_end: Mapped[datetime] = timestamp()
    source_updated_at: Mapped[datetime | None] = timestamp()
    retrieved_at: Mapped[datetime] = timestamp()
    value: Mapped[float | None] = mapped_column(Float)
    raw_unit: Mapped[str] = mapped_column(String(32))
    quality_flags: Mapped[list] = mapped_column(JSONB, default=list)
    revision: Mapped[int] = mapped_column(default=1)
    observed_at: Mapped[datetime | None] = timestamp()
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    timestamp_semantics: Mapped[str | None] = mapped_column(String(40))


def observation_constraints(domain):
    return (
        ForeignKeyConstraint(["series_id", "domain"], ["series.id", "series.domain"]),
        UniqueConstraint("series_id", "period_start", "period_end", "revision"),
        CheckConstraint(f"domain='{domain}'", name="domain"),
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="latitude"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="longitude"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="coordinate_pair"),
        CheckConstraint("period_end > period_start AND revision > 0", name="period_revision"),
        CheckConstraint(
            "value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name="finite_value",
        ),
    )


class AirQualityObservation(Observation, Record, Base):
    __tablename__ = "air_quality_observations"
    domain: Mapped[str] = mapped_column(String(16), default="air_quality")
    series: Mapped[Series] = relationship()
    __table_args__ = observation_constraints("air_quality") + (
        CheckConstraint("value IS NULL OR value >= 0", name="nonnegative"),
        Index("ix_air_observation_series_end", "series_id", "period_end"),
        Index("ix_air_current_seek", "series_id", "period_end", "period_start", "revision"),
    )


class WeatherObservation(Observation, Record, Base):
    __tablename__ = "weather_observations"
    domain: Mapped[str] = mapped_column(String(16), default="weather")
    series: Mapped[Series] = relationship()
    __table_args__ = observation_constraints("weather") + (
        Index("ix_weather_observation_series_end", "series_id", "period_end"),
        Index("ix_weather_current_seek", "series_id", "period_end", "period_start", "revision"),
    )


class DatasetVersion(Record, Base):
    __tablename__ = "dataset_versions"
    name: Mapped[str] = mapped_column(String(200))
    manifest_uri: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64), unique=True)
    provenance: Mapped[dict] = mapped_column(JSONB)
    period_start: Mapped[datetime] = timestamp()
    period_end: Mapped[datetime] = timestamp()
    row_count: Mapped[int] = mapped_column(Integer)
    feature_schema_version: Mapped[str] = mapped_column(String(40))
    created_by: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    __table_args__ = (
        CheckConstraint("row_count >= 0 AND period_end > period_start", name="dataset_range"),
    )


class TrainingRun(Record, Base):
    __tablename__ = "training_runs"
    dataset_version_id: Mapped[uuid.UUID] = fk("dataset_versions.id")
    job_id: Mapped[uuid.UUID | None] = fk("jobs.id")
    algorithm: Mapped[str] = mapped_column(String(64))
    configuration: Mapped[dict] = mapped_column(JSONB)
    random_seed: Mapped[int] = mapped_column(Integer)
    started_at: Mapped[datetime] = timestamp()
    finished_at: Mapped[datetime | None] = timestamp()
    status: Mapped[str] = mapped_column(String(16))
    code_revision: Mapped[str] = mapped_column(String(64))
    environment_uri: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','succeeded','failed')", name="status"),
    )


class ModelVersion(Record, Base):
    __tablename__ = "model_versions"
    training_run_id: Mapped[uuid.UUID] = fk("training_runs.id")
    location_id: Mapped[uuid.UUID | None] = fk("locations.id")
    version: Mapped[str] = mapped_column(String(100), unique=True)
    artifact_uri: Mapped[str] = mapped_column(Text)
    checksum: Mapped[str] = mapped_column(String(64))
    target: Mapped[str] = mapped_column(String(32))
    horizon_hours: Mapped[int] = mapped_column(Integer)
    feature_schema_version: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16))
    promoted_by: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    model_details: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    training_run: Mapped[TrainingRun] = relationship()
    __table_args__ = (
        CheckConstraint("horizon_hours BETWEEN 1 AND 72", name="horizon"),
        CheckConstraint("status IN ('registered','validated','active','retired')", name="status"),
        Index(
            "uq_active_model_scope",
            "target",
            "location_id",
            "horizon_hours",
            unique=True,
            postgresql_where=text("status='active'"),
            postgresql_nulls_not_distinct=True,
        ),
    )


class ModelEvaluationMetric(Record, Base):
    __tablename__ = "model_evaluation_metrics"
    model_version_id: Mapped[uuid.UUID] = fk("model_versions.id")
    location_id: Mapped[uuid.UUID | None] = fk("locations.id")
    split: Mapped[str] = mapped_column(String(16))
    horizon_hours: Mapped[int] = mapped_column(Integer)
    metric: Mapped[str] = mapped_column(String(32))
    value: Mapped[float | None] = mapped_column(Float)
    undefined_reason: Mapped[str | None] = mapped_column(Text)
    n_samples: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(24))
    __table_args__ = (
        UniqueConstraint(
            "model_version_id",
            "split",
            "location_id",
            "horizon_hours",
            "metric",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("split IN ('train','validation','test')", name="split"),
        CheckConstraint("n_samples >= 0 AND horizon_hours BETWEEN 1 AND 72", name="sample_horizon"),
        CheckConstraint(
            "(value IS NULL AND undefined_reason IS NOT NULL) OR (value IS NOT NULL AND undefined_reason IS NULL AND value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name="metric_value",
        ),
    )


class ForecastRun(Record, Base):
    __tablename__ = "forecast_runs"
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    station_id: Mapped[uuid.UUID | None] = fk("monitoring_stations.id")
    source_id: Mapped[uuid.UUID | None] = fk("data_sources.id")
    model_version_id: Mapped[uuid.UUID | None] = fk("model_versions.id")
    external_run_key: Mapped[str | None] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(32))
    issued_at: Mapped[datetime | None] = timestamp()
    available_at: Mapped[datetime] = timestamp()
    feature_cutoff_at: Mapped[datetime | None] = timestamp()
    retrieved_at: Mapped[datetime | None] = timestamp()
    payload_id: Mapped[uuid.UUID | None] = fk("source_payloads.id")
    source_metadata: Mapped[dict | None] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("source_id", "external_run_key", "location_id"),
        UniqueConstraint("model_version_id", "issued_at", "location_id", "feature_cutoff_at"),
        Index("ix_forecast_location_kind_issue", "location_id", "kind", "issued_at"),
        CheckConstraint(
            "(kind='external_forecast' AND source_id IS NOT NULL AND payload_id IS NOT NULL AND external_run_key IS NOT NULL AND model_version_id IS NULL) OR (kind='ml_prediction' AND model_version_id IS NOT NULL AND source_id IS NULL AND payload_id IS NULL AND external_run_key IS NULL)",
            name="origin_identity",
        ),
    )


class ForecastRecord(Record, Base):
    __tablename__ = "forecast_records"
    run_id: Mapped[uuid.UUID] = fk("forecast_runs.id")
    pollutant_or_weather_code: Mapped[str] = mapped_column(String(32))
    valid_at: Mapped[datetime] = timestamp()
    horizon_hours: Mapped[int] = mapped_column(Integer)
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    lower_bound: Mapped[float | None] = mapped_column(Float)
    upper_bound: Mapped[float | None] = mapped_column(Float)
    interval_method: Mapped[str | None] = mapped_column(String(100))
    interval_level: Mapped[float | None] = mapped_column(Float)
    quality_flags: Mapped[list] = mapped_column(JSONB, default=list)
    __table_args__ = (
        UniqueConstraint("run_id", "pollutant_or_weather_code", "valid_at"),
        Index("ix_forecast_record_run_valid", "run_id", "valid_at"),
        CheckConstraint("horizon_hours BETWEEN 1 AND 72", name="horizon"),
        CheckConstraint(
            "value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name="finite_value",
        ),
        CheckConstraint(
            "(lower_bound IS NULL AND upper_bound IS NULL AND interval_method IS NULL AND interval_level IS NULL) OR (lower_bound IS NOT NULL AND upper_bound IS NOT NULL AND interval_method IS NOT NULL AND interval_level IS NOT NULL AND lower_bound <= upper_bound AND interval_level > 0 AND interval_level < 1 AND lower_bound > '-Infinity'::float8 AND upper_bound < 'Infinity'::float8)",
            name="interval",
        ),
    )


class AQIResult(Record, Base):
    __tablename__ = "aqi_results"
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    station_id: Mapped[uuid.UUID | None] = fk("monitoring_stations.id")
    standard_id: Mapped[uuid.UUID] = fk("aqi_standards.id")
    window_start: Mapped[datetime] = timestamp()
    window_end: Mapped[datetime] = timestamp()
    data_kind: Mapped[str] = mapped_column(String(32))
    forecast_run_id: Mapped[uuid.UUID | None] = fk("forecast_runs.id")
    value: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str | None] = mapped_column(String(32))
    dominant_pollutant: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str | None] = mapped_column(Text)
    input_hash: Mapped[str] = mapped_column(String(64))
    __table_args__ = (
        UniqueConstraint("input_hash", "standard_id"),
        Index("ix_aqi_location_window", "location_id", "window_end"),
        CheckConstraint("window_end > window_start", name="window"),
        CheckConstraint(
            "status IN ('available','insufficient_data','out_of_range')", name="status"
        ),
        CheckConstraint("value IS NULL OR value BETWEEN 0 AND 500", name="value"),
        CheckConstraint(
            "(data_kind IN ('station_observation','modelled_estimate') AND forecast_run_id IS NULL) OR (data_kind IN ('external_forecast','ml_prediction') AND forecast_run_id IS NOT NULL)",
            name="origin",
        ),
        CheckConstraint(
            "(status='available' AND value IS NOT NULL AND category IS NOT NULL) OR (status<>'available' AND value IS NULL AND reason IS NOT NULL)",
            name="availability",
        ),
    )


class AQIInput(Record, Base):
    __tablename__ = "aqi_inputs"
    aqi_result_id: Mapped[uuid.UUID] = fk("aqi_results.id")
    air_quality_observation_id: Mapped[uuid.UUID | None] = fk("air_quality_observations.id")
    forecast_record_id: Mapped[uuid.UUID | None] = fk("forecast_records.id")
    pollutant: Mapped[str] = mapped_column(String(32))
    valid_hours: Mapped[int] = mapped_column(Integer)
    sub_index: Mapped[float | None] = mapped_column(Float)
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(air_quality_observation_id,forecast_record_id)=1", name="one_input"
        ),
        CheckConstraint("valid_hours BETWEEN 0 AND 24", name="hours"),
    )


class PredictionExplanation(Record, Base):
    __tablename__ = "prediction_explanations"
    forecast_record_id: Mapped[uuid.UUID] = fk("forecast_records.id")
    method: Mapped[str] = mapped_column(String(32))
    artifact_uri: Mapped[str] = mapped_column(Text)
    base_value: Mapped[float | None] = mapped_column(Float)
    feature_schema_version: Mapped[str] = mapped_column(String(40))
    limitations: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("forecast_record_id", "method"),)


class Insight(Record, Base):
    __tablename__ = "insights"
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    aqi_result_id: Mapped[uuid.UUID | None] = fk("aqi_results.id")
    forecast_run_id: Mapped[uuid.UUID | None] = fk("forecast_runs.id")
    evidence_window: Mapped[dict] = mapped_column(JSONB)
    rule_version: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSONB)
    generated_at: Mapped[datetime] = timestamp()


class AdvisoryRule(Record, Base):
    __tablename__ = "advisory_rules"
    standard_id: Mapped[uuid.UUID] = fk("aqi_standards.id")
    category: Mapped[str] = mapped_column(String(32))
    version: Mapped[str] = mapped_column(String(40))
    guidance: Mapped[dict] = mapped_column(JSONB)
    authority_url: Mapped[str] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = timestamp()
    __table_args__ = (UniqueConstraint("standard_id", "category", "version"),)


class AlertRule(MutableRecord, Base):
    __tablename__ = "alert_rules"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    location_id: Mapped[uuid.UUID] = fk("locations.id")
    metric: Mapped[str] = mapped_column(String(32))
    threshold: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24))
    standard_id: Mapped[uuid.UUID | None] = fk("aqi_standards.id")
    data_kind: Mapped[str] = mapped_column(String(32))
    channel: Mapped[str] = mapped_column(String(16))
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60)
    enabled: Mapped[bool] = mapped_column(default=True)
    deleted_at: Mapped[datetime | None] = timestamp()
    user: Mapped[User] = relationship(back_populates="alerts")
    __table_args__ = (
        Index("ix_alert_user_enabled", "user_id", "enabled"),
        CheckConstraint("threshold >= 0 AND threshold < 'Infinity'::float8", name="threshold"),
        CheckConstraint("cooldown_minutes BETWEEN 15 AND 10080", name="cooldown"),
        CheckConstraint("channel IN ('in_app','email')", name="channel"),
        CheckConstraint(
            "data_kind IN ('station_observation','modelled_estimate','external_forecast','ml_prediction')",
            name="kind",
        ),
        CheckConstraint(
            "(metric='aqi' AND standard_id IS NOT NULL AND unit='index' AND threshold<=500) OR (metric='co' AND standard_id IS NULL AND unit='mg/m³') OR (metric IN ('pm25','pm10','no2','so2','o3','nh3','pb') AND standard_id IS NULL AND unit='µg/m³')",
            name="metric_unit_standard",
        ),
    )


class NotificationConsent(Record, Base):
    __tablename__ = "notification_consents"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    channel: Mapped[str] = mapped_column(String(16))
    granted_at: Mapped[datetime] = timestamp()
    revoked_at: Mapped[datetime | None] = timestamp()
    policy_version: Mapped[str] = mapped_column(String(40))
    __table_args__ = (CheckConstraint("channel='email'", name="channel"),)


class AlertEvent(Record, Base):
    __tablename__ = "alert_events"
    rule_id: Mapped[uuid.UUID] = fk("alert_rules.id", ondelete="CASCADE")
    aqi_result_id: Mapped[uuid.UUID | None] = fk("aqi_results.id")
    forecast_record_id: Mapped[uuid.UUID | None] = fk("forecast_records.id")
    air_quality_observation_id: Mapped[uuid.UUID | None] = fk("air_quality_observations.id")
    triggered_at: Mapped[datetime] = timestamp()
    dedup_key: Mapped[str] = mapped_column(String(255), unique=True)
    evidence: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        Index("ix_alert_events_rule_time", "rule_id", "triggered_at"),
        CheckConstraint(
            "num_nonnulls(aqi_result_id,forecast_record_id,air_quality_observation_id)=1",
            name="one_evidence",
        ),
    )


class NotificationDelivery(MutableRecord, Base):
    __tablename__ = "notification_deliveries"
    alert_event_id: Mapped[uuid.UUID] = fk("alert_events.id", ondelete="CASCADE")
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime | None] = timestamp()
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    delivered_at: Mapped[datetime | None] = timestamp()
    __table_args__ = (
        UniqueConstraint("alert_event_id", "channel"),
        CheckConstraint("status IN ('queued','sent','failed','suppressed')", name="status"),
        CheckConstraint("attempts >= 0", name="attempts"),
    )


class SystemAuditLog(Record, Base):
    __tablename__ = "system_audit_logs"
    actor_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    action: Mapped[str] = mapped_column(String(100))
    resource_type: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[uuid.UUID | None] = mapped_column()
    request_id: Mapped[str] = mapped_column(String(36))
    occurred_at: Mapped[datetime] = timestamp(index=True)
    redacted_details: Mapped[dict] = mapped_column(JSONB, default=dict)


class ProviderHttpCache(Record, Base):
    __tablename__ = "provider_http_cache"
    cache_key: Mapped[str] = mapped_column(String(64), unique=True)
    provider: Mapped[str] = mapped_column(String(64), index=True)
    body: Mapped[dict | list] = mapped_column(JSONB)
    fetched_at: Mapped[datetime] = timestamp()
    expires_at: Mapped[datetime] = timestamp(index=True)


class ProviderState(Record, Base):
    __tablename__ = "provider_states"
    provider: Mapped[str] = mapped_column(String(64), unique=True)
    next_request_at: Mapped[datetime] = timestamp()
    failures: Mapped[int] = mapped_column(default=0)


class IngestionRejection(Record, Base):
    __tablename__ = "ingestion_rejections"
    run_id: Mapped[uuid.UUID] = fk("ingestion_runs.id")
    payload_id: Mapped[uuid.UUID | None] = fk("source_payloads.id")
    reason: Mapped[str] = mapped_column(String(80))
    row_reference: Mapped[dict] = mapped_column(JSONB)


class PredictionScore(Record, Base):
    __tablename__ = "prediction_scores"
    forecast_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("forecast_records.id"), unique=True
    )
    observation_id: Mapped[uuid.UUID] = fk("air_quality_observations.id")
    model_version_id: Mapped[uuid.UUID] = fk("model_versions.id")
    evaluated_at: Mapped[datetime] = timestamp()
    actual_value: Mapped[float] = mapped_column(Float)
    error: Mapped[float] = mapped_column(Float)
    target_kind: Mapped[str] = mapped_column(String(32))
    __table_args__ = (
        CheckConstraint(
            "actual_value >= 0 AND actual_value < 'Infinity'::float8 AND error > '-Infinity'::float8 AND error < 'Infinity'::float8",
            name="finite_score",
        ),
    )


class ModelMonitoringRun(Record, Base):
    __tablename__ = "model_monitoring_runs"
    model_version_id: Mapped[uuid.UUID] = fk("model_versions.id")
    evaluated_at: Mapped[datetime] = timestamp(index=True)
    summary: Mapped[dict] = mapped_column(JSONB)
