"""initial backend foundation

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Reviewed initial schema; deliberately contains no data seeds.
    op.create_table(
        "aqi_standards",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("version", sa.String(length=40), nullable=False),
        sa.Column("authority_url", sa.Text(), nullable=False),
        sa.Column("rules_checksum", sa.String(length=64), nullable=False),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aqi_standards")),
        sa.UniqueConstraint("code", "version", name=op.f("uq_aqi_standards_code")),
    )
    op.create_table(
        "data_sources",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("license_url", sa.Text(), nullable=True),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("config_reference", sa.String(length=255), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_sources")),
        sa.UniqueConstraint("code", name=op.f("uq_data_sources_code")),
    )
    op.create_table(
        "jobs",
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("worker_id", sa.String(length=100), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed','dead_letter')",
            name=op.f("ck_jobs_status"),
        ),
        sa.CheckConstraint("attempts >= 0 AND max_attempts > 0", name=op.f("ck_jobs_attempts")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_jobs_idempotency_key")),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"], unique=False)
    op.create_table(
        "locations",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("region", sa.String(length=200), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("geocoder_ref", sa.String(length=255), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("country_code ~ '^[A-Z]{2}$'", name=op.f("ck_locations_country_code")),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name=op.f("ck_locations_latitude")),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name=op.f("ck_locations_longitude")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
    )
    op.create_index(op.f("ix_locations_country_code"), "locations", ["country_code"], unique=False)
    op.create_index(op.f("ix_locations_name"), "locations", ["name"], unique=False)
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=16), server_default="member", nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('member','admin')", name=op.f("ck_users_role")),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_users_normalized_email")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "advisory_rules",
        sa.Column("standard_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=40), nullable=False),
        sa.Column("guidance", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("authority_url", sa.Text(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["standard_id"],
            ["aqi_standards.id"],
            name=op.f("fk_advisory_rules_standard_id_aqi_standards"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_advisory_rules")),
        sa.UniqueConstraint(
            "standard_id", "category", "version", name=op.f("uq_advisory_rules_standard_id")
        ),
    )
    op.create_index(
        op.f("ix_advisory_rules_standard_id"), "advisory_rules", ["standard_id"], unique=False
    )
    op.create_table(
        "alert_rules",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("metric", sa.String(length=32), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("standard_id", sa.Uuid(), nullable=True),
        sa.Column("data_kind", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("cooldown_minutes", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(metric='aqi' AND standard_id IS NOT NULL AND unit='index' AND threshold<=500) OR (metric='co' AND standard_id IS NULL AND unit='mg/mÂ³') OR (metric IN ('pm25','pm10','no2','so2','o3','nh3','pb') AND standard_id IS NULL AND unit='Âµg/mÂ³')",
            name=op.f("ck_alert_rules_metric_unit_standard"),
        ),
        sa.CheckConstraint("channel IN ('in_app','email')", name=op.f("ck_alert_rules_channel")),
        sa.CheckConstraint(
            "data_kind IN ('station_observation','modelled_estimate','external_forecast','ml_prediction')",
            name=op.f("ck_alert_rules_kind"),
        ),
        sa.CheckConstraint(
            "threshold >= 0 AND threshold < 'Infinity'::float8",
            name=op.f("ck_alert_rules_threshold"),
        ),
        sa.CheckConstraint(
            "cooldown_minutes BETWEEN 15 AND 10080", name=op.f("ck_alert_rules_cooldown")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_alert_rules_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["standard_id"],
            ["aqi_standards.id"],
            name=op.f("fk_alert_rules_standard_id_aqi_standards"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_alert_rules_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alert_rules")),
    )
    op.create_index(
        op.f("ix_alert_rules_location_id"), "alert_rules", ["location_id"], unique=False
    )
    op.create_index(
        op.f("ix_alert_rules_standard_id"), "alert_rules", ["standard_id"], unique=False
    )
    op.create_index(op.f("ix_alert_rules_user_id"), "alert_rules", ["user_id"], unique=False)
    op.create_index("ix_alert_user_enabled", "alert_rules", ["user_id", "enabled"], unique=False)
    op.create_table(
        "auth_sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=64), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_auth_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_sessions")),
        sa.UniqueConstraint("refresh_token_hash", name=op.f("uq_auth_sessions_refresh_token_hash")),
    )
    op.create_index(
        op.f("ix_auth_sessions_family_id"), "auth_sessions", ["family_id"], unique=False
    )
    op.create_index(op.f("ix_auth_sessions_user_id"), "auth_sessions", ["user_id"], unique=False)
    op.create_table(
        "dataset_versions",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("manifest_uri", sa.Text(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("feature_schema_version", sa.String(length=40), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "row_count >= 0 AND period_end > period_start",
            name=op.f("ck_dataset_versions_dataset_range"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_dataset_versions_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dataset_versions")),
        sa.UniqueConstraint("checksum", name=op.f("uq_dataset_versions_checksum")),
    )
    op.create_index(
        op.f("ix_dataset_versions_created_by"), "dataset_versions", ["created_by"], unique=False
    )
    op.create_table(
        "ingestion_runs",
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("read_count", sa.Integer(), nullable=False),
        sa.Column("accepted_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('running','succeeded','partial','failed')",
            name=op.f("ck_ingestion_runs_status"),
        ),
        sa.CheckConstraint(
            "read_count >= 0 AND accepted_count >= 0 AND rejected_count >= 0",
            name=op.f("ck_ingestion_runs_counts"),
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name=op.f("fk_ingestion_runs_job_id_jobs")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_ingestion_runs_source_id_data_sources"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_runs")),
    )
    op.create_index(op.f("ix_ingestion_runs_job_id"), "ingestion_runs", ["job_id"], unique=False)
    op.create_index(
        op.f("ix_ingestion_runs_source_id"), "ingestion_runs", ["source_id"], unique=False
    )
    op.create_index(
        "ix_ingestion_source_started", "ingestion_runs", ["source_id", "started_at"], unique=False
    )
    op.create_table(
        "monitoring_stations",
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("operator", sa.String(length=200), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "latitude BETWEEN -90 AND 90", name=op.f("ck_monitoring_stations_latitude")
        ),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180", name=op.f("ck_monitoring_stations_longitude")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_monitoring_stations_location_id_locations"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            name=op.f("fk_monitoring_stations_source_id_data_sources"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_monitoring_stations")),
        sa.UniqueConstraint(
            "id", "source_id", "location_id", name=op.f("uq_monitoring_stations_id")
        ),
        sa.UniqueConstraint(
            "source_id", "external_id", name=op.f("uq_monitoring_stations_source_id")
        ),
    )
    op.create_index(
        op.f("ix_monitoring_stations_location_id"),
        "monitoring_stations",
        ["location_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monitoring_stations_source_id"), "monitoring_stations", ["source_id"], unique=False
    )
    op.create_table(
        "notification_consents",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("policy_version", sa.String(length=40), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("channel='email'", name=op.f("ck_notification_consents_channel")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_notification_consents_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_consents")),
    )
    op.create_index(
        op.f("ix_notification_consents_user_id"), "notification_consents", ["user_id"], unique=False
    )
    op.create_table(
        "saved_locations",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=True),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_saved_locations_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_saved_locations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "location_id", name=op.f("pk_saved_locations")),
    )
    op.create_table(
        "system_audit_logs",
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=True),
        sa.Column("request_id", sa.String(length=36), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("redacted_details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_system_audit_logs_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_system_audit_logs")),
    )
    op.create_index(
        op.f("ix_system_audit_logs_actor_id"), "system_audit_logs", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_system_audit_logs_occurred_at"), "system_audit_logs", ["occurred_at"], unique=False
    )
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("theme", sa.String(length=16), nullable=False),
        sa.Column("default_location_id", sa.Uuid(), nullable=True),
        sa.Column("aqi_standard_id", sa.Uuid(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "theme IN ('light','dark','system')", name=op.f("ck_user_preferences_theme")
        ),
        sa.ForeignKeyConstraint(
            ["aqi_standard_id"],
            ["aqi_standards.id"],
            name=op.f("fk_user_preferences_aqi_standard_id_aqi_standards"),
        ),
        sa.ForeignKeyConstraint(
            ["default_location_id"],
            ["locations.id"],
            name=op.f("fk_user_preferences_default_location_id_locations"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_preferences")),
        sa.UniqueConstraint("user_id", name=op.f("uq_user_preferences_user_id")),
    )
    op.create_index(
        op.f("ix_user_preferences_aqi_standard_id"),
        "user_preferences",
        ["aqi_standard_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_user_preferences_default_location_id"),
        "user_preferences",
        ["default_location_id"],
        unique=False,
    )
    op.create_table(
        "series",
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=True),
        sa.Column("external_key", sa.String(length=255), nullable=False),
        sa.Column("variable_code", sa.String(length=32), nullable=False),
        sa.Column("canonical_unit", sa.String(length=24), nullable=False),
        sa.Column("domain", sa.String(length=16), nullable=False),
        sa.Column("data_kind", sa.String(length=32), nullable=False),
        sa.Column("spatial_support", sa.String(length=16), nullable=False),
        sa.Column("grid_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(data_kind='station_observation' AND spatial_support='station' AND station_id IS NOT NULL) OR (data_kind='modelled_estimate' AND spatial_support='grid' AND station_id IS NULL)",
            name=op.f("ck_series_support_kind"),
        ),
        sa.CheckConstraint(
            "(domain='air_quality' AND ((variable_code IN ('pm25','pm10','no2','so2','o3','nh3','pb') AND canonical_unit = 'Âµg/mÂ³') OR (variable_code='co' AND canonical_unit='mg/mÂ³'))) OR (domain='weather' AND ((variable_code='temperature' AND canonical_unit='Â°C') OR (variable_code='humidity' AND canonical_unit='%%') OR (variable_code='wind_speed' AND canonical_unit='m/s')))",
            name=op.f("ck_series_variable_unit"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_series_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_series_source_id_data_sources")
        ),
        sa.ForeignKeyConstraint(
            ["station_id", "source_id", "location_id"],
            [
                "monitoring_stations.id",
                "monitoring_stations.source_id",
                "monitoring_stations.location_id",
            ],
            name=op.f("fk_series_station_id_monitoring_stations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_series")),
        sa.UniqueConstraint("id", "domain", name=op.f("uq_series_id")),
        sa.UniqueConstraint("source_id", "external_key", name=op.f("uq_series_source_id")),
    )
    op.create_index(op.f("ix_series_location_id"), "series", ["location_id"], unique=False)
    op.create_index(op.f("ix_series_source_id"), "series", ["source_id"], unique=False)
    op.create_index(op.f("ix_series_station_id"), "series", ["station_id"], unique=False)
    op.create_table(
        "source_payloads",
        sa.Column("ingestion_run_id", sa.Uuid(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_uri", sa.Text(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["ingestion_run_id"],
            ["ingestion_runs.id"],
            name=op.f("fk_source_payloads_ingestion_run_id_ingestion_runs"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_payloads")),
        sa.UniqueConstraint(
            "ingestion_run_id", "content_hash", name=op.f("uq_source_payloads_ingestion_run_id")
        ),
    )
    op.create_index(
        op.f("ix_source_payloads_ingestion_run_id"),
        "source_payloads",
        ["ingestion_run_id"],
        unique=False,
    )
    op.create_table(
        "training_runs",
        sa.Column("dataset_version_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("code_revision", sa.String(length=64), nullable=False),
        sa.Column("environment_uri", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name=op.f("ck_training_runs_status"),
        ),
        sa.ForeignKeyConstraint(
            ["dataset_version_id"],
            ["dataset_versions.id"],
            name=op.f("fk_training_runs_dataset_version_id_dataset_versions"),
        ),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], name=op.f("fk_training_runs_job_id_jobs")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_training_runs")),
    )
    op.create_index(
        op.f("ix_training_runs_dataset_version_id"),
        "training_runs",
        ["dataset_version_id"],
        unique=False,
    )
    op.create_index(op.f("ix_training_runs_job_id"), "training_runs", ["job_id"], unique=False)
    op.create_table(
        "air_quality_observations",
        sa.Column("domain", sa.String(length=16), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("payload_id", sa.Uuid(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("raw_unit", sa.String(length=32), nullable=False),
        sa.Column("quality_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("domain='air_quality'", name=op.f("ck_air_quality_observations_domain")),
        sa.CheckConstraint(
            "value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name=op.f("ck_air_quality_observations_finite_value"),
        ),
        sa.CheckConstraint(
            "period_end > period_start AND revision > 0",
            name=op.f("ck_air_quality_observations_period_revision"),
        ),
        sa.CheckConstraint(
            "value IS NULL OR value >= 0", name=op.f("ck_air_quality_observations_nonnegative")
        ),
        sa.ForeignKeyConstraint(
            ["payload_id"],
            ["source_payloads.id"],
            name=op.f("fk_air_quality_observations_payload_id_source_payloads"),
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "domain"],
            ["series.id", "series.domain"],
            name=op.f("fk_air_quality_observations_series_id_series"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_air_quality_observations")),
        sa.UniqueConstraint(
            "series_id",
            "period_start",
            "period_end",
            "revision",
            name=op.f("uq_air_quality_observations_series_id"),
        ),
    )
    op.create_index(
        "ix_air_observation_series_end",
        "air_quality_observations",
        ["series_id", "period_end"],
        unique=False,
    )
    op.create_index(
        op.f("ix_air_quality_observations_payload_id"),
        "air_quality_observations",
        ["payload_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_air_quality_observations_series_id"),
        "air_quality_observations",
        ["series_id"],
        unique=False,
    )
    op.create_table(
        "model_versions",
        sa.Column("training_run_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("artifact_uri", sa.Text(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("target", sa.String(length=32), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False),
        sa.Column("feature_schema_version", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("promoted_by", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('registered','validated','active','retired')",
            name=op.f("ck_model_versions_status"),
        ),
        sa.CheckConstraint(
            "horizon_hours BETWEEN 1 AND 72", name=op.f("ck_model_versions_horizon")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_model_versions_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["promoted_by"],
            ["users.id"],
            name=op.f("fk_model_versions_promoted_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["training_run_id"],
            ["training_runs.id"],
            name=op.f("fk_model_versions_training_run_id_training_runs"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_versions")),
        sa.UniqueConstraint("version", name=op.f("uq_model_versions_version")),
    )
    op.create_index(
        op.f("ix_model_versions_location_id"), "model_versions", ["location_id"], unique=False
    )
    op.create_index(
        op.f("ix_model_versions_promoted_by"), "model_versions", ["promoted_by"], unique=False
    )
    op.create_index(
        op.f("ix_model_versions_training_run_id"),
        "model_versions",
        ["training_run_id"],
        unique=False,
    )
    op.create_index(
        "uq_active_model_scope",
        "model_versions",
        ["target", "location_id", "horizon_hours"],
        unique=True,
        postgresql_where=sa.text("status='active'"),
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "weather_observations",
        sa.Column("domain", sa.String(length=16), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("payload_id", sa.Uuid(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("raw_unit", sa.String(length=32), nullable=False),
        sa.Column("quality_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("domain='weather'", name=op.f("ck_weather_observations_domain")),
        sa.CheckConstraint(
            "value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name=op.f("ck_weather_observations_finite_value"),
        ),
        sa.CheckConstraint(
            "period_end > period_start AND revision > 0",
            name=op.f("ck_weather_observations_period_revision"),
        ),
        sa.ForeignKeyConstraint(
            ["payload_id"],
            ["source_payloads.id"],
            name=op.f("fk_weather_observations_payload_id_source_payloads"),
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "domain"],
            ["series.id", "series.domain"],
            name=op.f("fk_weather_observations_series_id_series"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_weather_observations")),
        sa.UniqueConstraint(
            "series_id",
            "period_start",
            "period_end",
            "revision",
            name=op.f("uq_weather_observations_series_id"),
        ),
    )
    op.create_index(
        "ix_weather_observation_series_end",
        "weather_observations",
        ["series_id", "period_end"],
        unique=False,
    )
    op.create_index(
        op.f("ix_weather_observations_payload_id"),
        "weather_observations",
        ["payload_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_weather_observations_series_id"),
        "weather_observations",
        ["series_id"],
        unique=False,
    )
    op.create_table(
        "forecast_runs",
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=True),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("model_version_id", sa.Uuid(), nullable=True),
        sa.Column("external_run_key", sa.String(length=255), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("feature_cutoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(kind='external_forecast' AND source_id IS NOT NULL AND payload_id IS NOT NULL AND external_run_key IS NOT NULL AND model_version_id IS NULL) OR (kind='ml_prediction' AND model_version_id IS NOT NULL AND source_id IS NULL AND payload_id IS NULL AND external_run_key IS NULL)",
            name=op.f("ck_forecast_runs_origin_identity"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_forecast_runs_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_forecast_runs_model_version_id_model_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["payload_id"],
            ["source_payloads.id"],
            name=op.f("fk_forecast_runs_payload_id_source_payloads"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_forecast_runs_source_id_data_sources")
        ),
        sa.ForeignKeyConstraint(
            ["station_id"],
            ["monitoring_stations.id"],
            name=op.f("fk_forecast_runs_station_id_monitoring_stations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_runs")),
        sa.UniqueConstraint(
            "model_version_id",
            "issued_at",
            "location_id",
            "feature_cutoff_at",
            name=op.f("uq_forecast_runs_model_version_id"),
        ),
        sa.UniqueConstraint(
            "source_id", "external_run_key", "location_id", name=op.f("uq_forecast_runs_source_id")
        ),
    )
    op.create_index(
        "ix_forecast_location_kind_issue",
        "forecast_runs",
        ["location_id", "kind", "issued_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_forecast_runs_location_id"), "forecast_runs", ["location_id"], unique=False
    )
    op.create_index(
        op.f("ix_forecast_runs_model_version_id"),
        "forecast_runs",
        ["model_version_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_forecast_runs_payload_id"), "forecast_runs", ["payload_id"], unique=False
    )
    op.create_index(
        op.f("ix_forecast_runs_source_id"), "forecast_runs", ["source_id"], unique=False
    )
    op.create_index(
        op.f("ix_forecast_runs_station_id"), "forecast_runs", ["station_id"], unique=False
    )
    op.create_table(
        "model_evaluation_metrics",
        sa.Column("model_version_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("split", sa.String(length=16), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False),
        sa.Column("metric", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("undefined_reason", sa.Text(), nullable=True),
        sa.Column("n_samples", sa.Integer(), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(value IS NULL AND undefined_reason IS NOT NULL) OR (value IS NOT NULL AND undefined_reason IS NULL AND value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name=op.f("ck_model_evaluation_metrics_metric_value"),
        ),
        sa.CheckConstraint(
            "split IN ('train','validation','test')", name=op.f("ck_model_evaluation_metrics_split")
        ),
        sa.CheckConstraint(
            "n_samples >= 0 AND horizon_hours BETWEEN 1 AND 72",
            name=op.f("ck_model_evaluation_metrics_sample_horizon"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_model_evaluation_metrics_location_id_locations"),
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_model_evaluation_metrics_model_version_id_model_versions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_evaluation_metrics")),
        sa.UniqueConstraint(
            "model_version_id",
            "split",
            "location_id",
            "horizon_hours",
            "metric",
            name=op.f("uq_model_evaluation_metrics_model_version_id"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(
        op.f("ix_model_evaluation_metrics_location_id"),
        "model_evaluation_metrics",
        ["location_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_model_evaluation_metrics_model_version_id"),
        "model_evaluation_metrics",
        ["model_version_id"],
        unique=False,
    )
    op.create_table(
        "aqi_results",
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=True),
        sa.Column("standard_id", sa.Uuid(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_kind", sa.String(length=32), nullable=False),
        sa.Column("forecast_run_id", sa.Uuid(), nullable=True),
        sa.Column("value", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=True),
        sa.Column("dominant_pollutant", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(data_kind IN ('station_observation','modelled_estimate') AND forecast_run_id IS NULL) OR (data_kind IN ('external_forecast','ml_prediction') AND forecast_run_id IS NOT NULL)",
            name=op.f("ck_aqi_results_origin"),
        ),
        sa.CheckConstraint(
            "(status='available' AND value IS NOT NULL AND category IS NOT NULL) OR (status<>'available' AND value IS NULL AND reason IS NOT NULL)",
            name=op.f("ck_aqi_results_availability"),
        ),
        sa.CheckConstraint(
            "status IN ('available','insufficient_data','out_of_range')",
            name=op.f("ck_aqi_results_status"),
        ),
        sa.CheckConstraint(
            "value IS NULL OR value BETWEEN 0 AND 500", name=op.f("ck_aqi_results_value")
        ),
        sa.CheckConstraint("window_end > window_start", name=op.f("ck_aqi_results_window")),
        sa.ForeignKeyConstraint(
            ["forecast_run_id"],
            ["forecast_runs.id"],
            name=op.f("fk_aqi_results_forecast_run_id_forecast_runs"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_aqi_results_location_id_locations")
        ),
        sa.ForeignKeyConstraint(
            ["standard_id"],
            ["aqi_standards.id"],
            name=op.f("fk_aqi_results_standard_id_aqi_standards"),
        ),
        sa.ForeignKeyConstraint(
            ["station_id"],
            ["monitoring_stations.id"],
            name=op.f("fk_aqi_results_station_id_monitoring_stations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aqi_results")),
        sa.UniqueConstraint("input_hash", "standard_id", name=op.f("uq_aqi_results_input_hash")),
    )
    op.create_index(
        "ix_aqi_location_window", "aqi_results", ["location_id", "window_end"], unique=False
    )
    op.create_index(
        op.f("ix_aqi_results_forecast_run_id"), "aqi_results", ["forecast_run_id"], unique=False
    )
    op.create_index(
        op.f("ix_aqi_results_location_id"), "aqi_results", ["location_id"], unique=False
    )
    op.create_index(
        op.f("ix_aqi_results_standard_id"), "aqi_results", ["standard_id"], unique=False
    )
    op.create_index(op.f("ix_aqi_results_station_id"), "aqi_results", ["station_id"], unique=False)
    op.create_table(
        "forecast_records",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("pollutant_or_weather_code", sa.String(length=32), nullable=False),
        sa.Column("valid_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("lower_bound", sa.Float(), nullable=True),
        sa.Column("upper_bound", sa.Float(), nullable=True),
        sa.Column("interval_method", sa.String(length=100), nullable=True),
        sa.Column("interval_level", sa.Float(), nullable=True),
        sa.Column("quality_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(lower_bound IS NULL AND upper_bound IS NULL AND interval_method IS NULL AND interval_level IS NULL) OR (lower_bound IS NOT NULL AND upper_bound IS NOT NULL AND interval_method IS NOT NULL AND interval_level IS NOT NULL AND lower_bound <= upper_bound AND interval_level > 0 AND interval_level < 1 AND lower_bound > '-Infinity'::float8 AND upper_bound < 'Infinity'::float8)",
            name=op.f("ck_forecast_records_interval"),
        ),
        sa.CheckConstraint(
            "value IS NULL OR (value > '-Infinity'::float8 AND value < 'Infinity'::float8)",
            name=op.f("ck_forecast_records_finite_value"),
        ),
        sa.CheckConstraint(
            "horizon_hours BETWEEN 1 AND 72", name=op.f("ck_forecast_records_horizon")
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["forecast_runs.id"], name=op.f("fk_forecast_records_run_id_forecast_runs")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_records")),
        sa.UniqueConstraint(
            "run_id",
            "pollutant_or_weather_code",
            "valid_at",
            name=op.f("uq_forecast_records_run_id"),
        ),
    )
    op.create_index(
        "ix_forecast_record_run_valid", "forecast_records", ["run_id", "valid_at"], unique=False
    )
    op.create_index(
        op.f("ix_forecast_records_run_id"), "forecast_records", ["run_id"], unique=False
    )
    op.create_table(
        "alert_events",
        sa.Column("rule_id", sa.Uuid(), nullable=False),
        sa.Column("aqi_result_id", sa.Uuid(), nullable=True),
        sa.Column("forecast_record_id", sa.Uuid(), nullable=True),
        sa.Column("air_quality_observation_id", sa.Uuid(), nullable=True),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dedup_key", sa.String(length=255), nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(aqi_result_id,forecast_record_id,air_quality_observation_id)=1",
            name=op.f("ck_alert_events_one_evidence"),
        ),
        sa.ForeignKeyConstraint(
            ["air_quality_observation_id"],
            ["air_quality_observations.id"],
            name=op.f("fk_alert_events_air_quality_observation_id_air_quality_observations"),
        ),
        sa.ForeignKeyConstraint(
            ["aqi_result_id"],
            ["aqi_results.id"],
            name=op.f("fk_alert_events_aqi_result_id_aqi_results"),
        ),
        sa.ForeignKeyConstraint(
            ["forecast_record_id"],
            ["forecast_records.id"],
            name=op.f("fk_alert_events_forecast_record_id_forecast_records"),
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            ["alert_rules.id"],
            name=op.f("fk_alert_events_rule_id_alert_rules"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alert_events")),
        sa.UniqueConstraint("dedup_key", name=op.f("uq_alert_events_dedup_key")),
    )
    op.create_index(
        op.f("ix_alert_events_air_quality_observation_id"),
        "alert_events",
        ["air_quality_observation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_alert_events_aqi_result_id"), "alert_events", ["aqi_result_id"], unique=False
    )
    op.create_index(
        op.f("ix_alert_events_forecast_record_id"),
        "alert_events",
        ["forecast_record_id"],
        unique=False,
    )
    op.create_index(op.f("ix_alert_events_rule_id"), "alert_events", ["rule_id"], unique=False)
    op.create_table(
        "aqi_inputs",
        sa.Column("aqi_result_id", sa.Uuid(), nullable=False),
        sa.Column("air_quality_observation_id", sa.Uuid(), nullable=True),
        sa.Column("forecast_record_id", sa.Uuid(), nullable=True),
        sa.Column("pollutant", sa.String(length=32), nullable=False),
        sa.Column("valid_hours", sa.Integer(), nullable=False),
        sa.Column("sub_index", sa.Float(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(air_quality_observation_id,forecast_record_id)=1",
            name=op.f("ck_aqi_inputs_one_input"),
        ),
        sa.CheckConstraint("valid_hours BETWEEN 0 AND 24", name=op.f("ck_aqi_inputs_hours")),
        sa.ForeignKeyConstraint(
            ["air_quality_observation_id"],
            ["air_quality_observations.id"],
            name=op.f("fk_aqi_inputs_air_quality_observation_id_air_quality_observations"),
        ),
        sa.ForeignKeyConstraint(
            ["aqi_result_id"],
            ["aqi_results.id"],
            name=op.f("fk_aqi_inputs_aqi_result_id_aqi_results"),
        ),
        sa.ForeignKeyConstraint(
            ["forecast_record_id"],
            ["forecast_records.id"],
            name=op.f("fk_aqi_inputs_forecast_record_id_forecast_records"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_aqi_inputs")),
    )
    op.create_index(
        op.f("ix_aqi_inputs_air_quality_observation_id"),
        "aqi_inputs",
        ["air_quality_observation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_aqi_inputs_aqi_result_id"), "aqi_inputs", ["aqi_result_id"], unique=False
    )
    op.create_index(
        op.f("ix_aqi_inputs_forecast_record_id"), "aqi_inputs", ["forecast_record_id"], unique=False
    )
    op.create_table(
        "insights",
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("aqi_result_id", sa.Uuid(), nullable=True),
        sa.Column("forecast_run_id", sa.Uuid(), nullable=True),
        sa.Column("evidence_window", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rule_version", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["aqi_result_id"],
            ["aqi_results.id"],
            name=op.f("fk_insights_aqi_result_id_aqi_results"),
        ),
        sa.ForeignKeyConstraint(
            ["forecast_run_id"],
            ["forecast_runs.id"],
            name=op.f("fk_insights_forecast_run_id_forecast_runs"),
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_insights_location_id_locations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insights")),
    )
    op.create_index(op.f("ix_insights_aqi_result_id"), "insights", ["aqi_result_id"], unique=False)
    op.create_index(
        op.f("ix_insights_forecast_run_id"), "insights", ["forecast_run_id"], unique=False
    )
    op.create_index(op.f("ix_insights_location_id"), "insights", ["location_id"], unique=False)
    op.create_table(
        "prediction_explanations",
        sa.Column("forecast_record_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("artifact_uri", sa.Text(), nullable=False),
        sa.Column("base_value", sa.Float(), nullable=True),
        sa.Column("feature_schema_version", sa.String(length=40), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["forecast_record_id"],
            ["forecast_records.id"],
            name=op.f("fk_prediction_explanations_forecast_record_id_forecast_records"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prediction_explanations")),
        sa.UniqueConstraint(
            "forecast_record_id",
            "method",
            name=op.f("uq_prediction_explanations_forecast_record_id"),
        ),
    )
    op.create_index(
        op.f("ix_prediction_explanations_forecast_record_id"),
        "prediction_explanations",
        ["forecast_record_id"],
        unique=False,
    )
    op.create_table(
        "notification_deliveries",
        sa.Column("alert_event_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued','sent','failed','suppressed')",
            name=op.f("ck_notification_deliveries_status"),
        ),
        sa.CheckConstraint("attempts >= 0", name=op.f("ck_notification_deliveries_attempts")),
        sa.ForeignKeyConstraint(
            ["alert_event_id"],
            ["alert_events.id"],
            name=op.f("fk_notification_deliveries_alert_event_id_alert_events"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notification_deliveries")),
        sa.UniqueConstraint(
            "alert_event_id", "channel", name=op.f("uq_notification_deliveries_alert_event_id")
        ),
    )
    op.create_index(
        op.f("ix_notification_deliveries_alert_event_id"),
        "notification_deliveries",
        ["alert_event_id"],
        unique=False,
    )


def downgrade():
    # Reviewed initial schema; deliberately contains no data seeds.
    op.drop_index(
        op.f("ix_notification_deliveries_alert_event_id"), table_name="notification_deliveries"
    )
    op.drop_table("notification_deliveries")
    op.drop_index(
        op.f("ix_prediction_explanations_forecast_record_id"), table_name="prediction_explanations"
    )
    op.drop_table("prediction_explanations")
    op.drop_index(op.f("ix_insights_location_id"), table_name="insights")
    op.drop_index(op.f("ix_insights_forecast_run_id"), table_name="insights")
    op.drop_index(op.f("ix_insights_aqi_result_id"), table_name="insights")
    op.drop_table("insights")
    op.drop_index(op.f("ix_aqi_inputs_forecast_record_id"), table_name="aqi_inputs")
    op.drop_index(op.f("ix_aqi_inputs_aqi_result_id"), table_name="aqi_inputs")
    op.drop_index(op.f("ix_aqi_inputs_air_quality_observation_id"), table_name="aqi_inputs")
    op.drop_table("aqi_inputs")
    op.drop_index(op.f("ix_alert_events_rule_id"), table_name="alert_events")
    op.drop_index(op.f("ix_alert_events_forecast_record_id"), table_name="alert_events")
    op.drop_index(op.f("ix_alert_events_aqi_result_id"), table_name="alert_events")
    op.drop_index(op.f("ix_alert_events_air_quality_observation_id"), table_name="alert_events")
    op.drop_table("alert_events")
    op.drop_index(op.f("ix_forecast_records_run_id"), table_name="forecast_records")
    op.drop_index("ix_forecast_record_run_valid", table_name="forecast_records")
    op.drop_table("forecast_records")
    op.drop_index(op.f("ix_aqi_results_station_id"), table_name="aqi_results")
    op.drop_index(op.f("ix_aqi_results_standard_id"), table_name="aqi_results")
    op.drop_index(op.f("ix_aqi_results_location_id"), table_name="aqi_results")
    op.drop_index(op.f("ix_aqi_results_forecast_run_id"), table_name="aqi_results")
    op.drop_index("ix_aqi_location_window", table_name="aqi_results")
    op.drop_table("aqi_results")
    op.drop_index(
        op.f("ix_model_evaluation_metrics_model_version_id"), table_name="model_evaluation_metrics"
    )
    op.drop_index(
        op.f("ix_model_evaluation_metrics_location_id"), table_name="model_evaluation_metrics"
    )
    op.drop_table("model_evaluation_metrics")
    op.drop_index(op.f("ix_forecast_runs_station_id"), table_name="forecast_runs")
    op.drop_index(op.f("ix_forecast_runs_source_id"), table_name="forecast_runs")
    op.drop_index(op.f("ix_forecast_runs_payload_id"), table_name="forecast_runs")
    op.drop_index(op.f("ix_forecast_runs_model_version_id"), table_name="forecast_runs")
    op.drop_index(op.f("ix_forecast_runs_location_id"), table_name="forecast_runs")
    op.drop_index("ix_forecast_location_kind_issue", table_name="forecast_runs")
    op.drop_table("forecast_runs")
    op.drop_index(op.f("ix_weather_observations_series_id"), table_name="weather_observations")
    op.drop_index(op.f("ix_weather_observations_payload_id"), table_name="weather_observations")
    op.drop_index("ix_weather_observation_series_end", table_name="weather_observations")
    op.drop_table("weather_observations")
    op.drop_index(
        "uq_active_model_scope",
        table_name="model_versions",
        postgresql_where=sa.text("status='active'"),
        postgresql_nulls_not_distinct=True,
    )
    op.drop_index(op.f("ix_model_versions_training_run_id"), table_name="model_versions")
    op.drop_index(op.f("ix_model_versions_promoted_by"), table_name="model_versions")
    op.drop_index(op.f("ix_model_versions_location_id"), table_name="model_versions")
    op.drop_table("model_versions")
    op.drop_index(
        op.f("ix_air_quality_observations_series_id"), table_name="air_quality_observations"
    )
    op.drop_index(
        op.f("ix_air_quality_observations_payload_id"), table_name="air_quality_observations"
    )
    op.drop_index("ix_air_observation_series_end", table_name="air_quality_observations")
    op.drop_table("air_quality_observations")
    op.drop_index(op.f("ix_training_runs_job_id"), table_name="training_runs")
    op.drop_index(op.f("ix_training_runs_dataset_version_id"), table_name="training_runs")
    op.drop_table("training_runs")
    op.drop_index(op.f("ix_source_payloads_ingestion_run_id"), table_name="source_payloads")
    op.drop_table("source_payloads")
    op.drop_index(op.f("ix_series_station_id"), table_name="series")
    op.drop_index(op.f("ix_series_source_id"), table_name="series")
    op.drop_index(op.f("ix_series_location_id"), table_name="series")
    op.drop_table("series")
    op.drop_index(op.f("ix_user_preferences_default_location_id"), table_name="user_preferences")
    op.drop_index(op.f("ix_user_preferences_aqi_standard_id"), table_name="user_preferences")
    op.drop_table("user_preferences")
    op.drop_index(op.f("ix_system_audit_logs_occurred_at"), table_name="system_audit_logs")
    op.drop_index(op.f("ix_system_audit_logs_actor_id"), table_name="system_audit_logs")
    op.drop_table("system_audit_logs")
    op.drop_table("saved_locations")
    op.drop_index(op.f("ix_notification_consents_user_id"), table_name="notification_consents")
    op.drop_table("notification_consents")
    op.drop_index(op.f("ix_monitoring_stations_source_id"), table_name="monitoring_stations")
    op.drop_index(op.f("ix_monitoring_stations_location_id"), table_name="monitoring_stations")
    op.drop_table("monitoring_stations")
    op.drop_index("ix_ingestion_source_started", table_name="ingestion_runs")
    op.drop_index(op.f("ix_ingestion_runs_source_id"), table_name="ingestion_runs")
    op.drop_index(op.f("ix_ingestion_runs_job_id"), table_name="ingestion_runs")
    op.drop_table("ingestion_runs")
    op.drop_index(op.f("ix_dataset_versions_created_by"), table_name="dataset_versions")
    op.drop_table("dataset_versions")
    op.drop_index(op.f("ix_auth_sessions_user_id"), table_name="auth_sessions")
    op.drop_index(op.f("ix_auth_sessions_family_id"), table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_index("ix_alert_user_enabled", table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_user_id"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_standard_id"), table_name="alert_rules")
    op.drop_index(op.f("ix_alert_rules_location_id"), table_name="alert_rules")
    op.drop_table("alert_rules")
    op.drop_index(op.f("ix_advisory_rules_standard_id"), table_name="advisory_rules")
    op.drop_table("advisory_rules")
    op.drop_table("users")
    op.drop_index(op.f("ix_locations_name"), table_name="locations")
    op.drop_index(op.f("ix_locations_country_code"), table_name="locations")
    op.drop_table("locations")
    op.drop_index("ix_jobs_status_run_after", table_name="jobs")
    op.drop_table("jobs")
    op.drop_table("data_sources")
    op.drop_table("aqi_standards")
