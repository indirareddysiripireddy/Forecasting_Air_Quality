"""environment provenance and shared provider cache

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # Reviewed Phase 3 schema extension; scientific data is not seeded.
    op.create_table(
        "provider_http_cache",
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("body", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_http_cache")),
        sa.UniqueConstraint("cache_key", name=op.f("uq_provider_http_cache_cache_key")),
    )
    op.create_index(
        op.f("ix_provider_http_cache_expires_at"),
        "provider_http_cache",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_provider_http_cache_provider"), "provider_http_cache", ["provider"], unique=False
    )
    op.create_table(
        "provider_states",
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("next_request_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_states")),
        sa.UniqueConstraint("provider", name=op.f("uq_provider_states_provider")),
    )
    op.create_table(
        "ingestion_rejections",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("payload_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(length=80), nullable=False),
        sa.Column("row_reference", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["payload_id"],
            ["source_payloads.id"],
            name=op.f("fk_ingestion_rejections_payload_id_source_payloads"),
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["ingestion_runs.id"],
            name=op.f("fk_ingestion_rejections_run_id_ingestion_runs"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_rejections")),
    )
    op.create_index(
        op.f("ix_ingestion_rejections_payload_id"),
        "ingestion_rejections",
        ["payload_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ingestion_rejections_run_id"), "ingestion_rejections", ["run_id"], unique=False
    )
    op.add_column(
        "air_quality_observations",
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("air_quality_observations", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("air_quality_observations", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column(
        "air_quality_observations",
        sa.Column("timestamp_semantics", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "forecast_runs",
        sa.Column("source_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.alter_column(
        "forecast_runs",
        "issued_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=True,
    )
    op.alter_column(
        "forecast_runs",
        "feature_cutoff_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=True,
    )
    op.add_column("ingestion_runs", sa.Column("location_id", sa.Uuid(), nullable=True))
    op.add_column(
        "ingestion_runs",
        sa.Column("duplicate_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "ingestion_runs",
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_index(
        op.f("ix_ingestion_runs_location_id"), "ingestion_runs", ["location_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_ingestion_runs_location_id_locations"),
        "ingestion_runs",
        "locations",
        ["location_id"],
        ["id"],
    )
    op.create_unique_constraint(op.f("uq_locations_geocoder_ref"), "locations", ["geocoder_ref"])
    op.add_column(
        "source_payloads",
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "weather_observations", sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("weather_observations", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("weather_observations", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column(
        "weather_observations",
        sa.Column("timestamp_semantics", sa.String(length=40), nullable=True),
    )


def downgrade():
    # Reviewed Phase 3 schema extension; scientific data is not seeded.
    op.drop_column("weather_observations", "timestamp_semantics")
    op.drop_column("weather_observations", "longitude")
    op.drop_column("weather_observations", "latitude")
    op.drop_column("weather_observations", "observed_at")
    op.drop_column("source_payloads", "raw_payload")
    op.drop_constraint(op.f("uq_locations_geocoder_ref"), "locations", type_="unique")
    op.drop_constraint(
        op.f("fk_ingestion_runs_location_id_locations"), "ingestion_runs", type_="foreignkey"
    )
    op.drop_index(op.f("ix_ingestion_runs_location_id"), table_name="ingestion_runs")
    op.drop_column("ingestion_runs", "details")
    op.drop_column("ingestion_runs", "duplicate_count")
    op.drop_column("ingestion_runs", "location_id")
    op.alter_column(
        "forecast_runs",
        "feature_cutoff_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=False,
    )
    op.alter_column(
        "forecast_runs",
        "issued_at",
        existing_type=postgresql.TIMESTAMP(timezone=True),
        nullable=False,
    )
    op.drop_column("forecast_runs", "source_metadata")
    op.drop_column("air_quality_observations", "timestamp_semantics")
    op.drop_column("air_quality_observations", "longitude")
    op.drop_column("air_quality_observations", "latitude")
    op.drop_column("air_quality_observations", "observed_at")
    op.drop_index(op.f("ix_ingestion_rejections_run_id"), table_name="ingestion_rejections")
    op.drop_index(op.f("ix_ingestion_rejections_payload_id"), table_name="ingestion_rejections")
    op.drop_table("ingestion_rejections")
    op.drop_table("provider_states")
    op.drop_index(op.f("ix_provider_http_cache_provider"), table_name="provider_http_cache")
    op.drop_index(op.f("ix_provider_http_cache_expires_at"), table_name="provider_http_cache")
    op.drop_table("provider_http_cache")
