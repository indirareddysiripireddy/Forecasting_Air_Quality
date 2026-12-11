"""ML experiment registry and monitoring

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    # Reviewed ML registry/monitoring schema; no scientific data or scores are seeded.
    op.create_table(
        "model_monitoring_runs",
        sa.Column("model_version_id", sa.Uuid(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_model_monitoring_runs_model_version_id_model_versions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_monitoring_runs")),
    )
    op.create_index(
        op.f("ix_model_monitoring_runs_evaluated_at"),
        "model_monitoring_runs",
        ["evaluated_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_model_monitoring_runs_model_version_id"),
        "model_monitoring_runs",
        ["model_version_id"],
        unique=False,
    )
    op.create_table(
        "prediction_scores",
        sa.Column("forecast_record_id", sa.Uuid(), nullable=False),
        sa.Column("observation_id", sa.Uuid(), nullable=False),
        sa.Column("model_version_id", sa.Uuid(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_value", sa.Float(), nullable=False),
        sa.Column("error", sa.Float(), nullable=False),
        sa.Column("target_kind", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "actual_value >= 0 AND actual_value < 'Infinity'::float8 AND error > '-Infinity'::float8 AND error < 'Infinity'::float8",
            name=op.f("ck_prediction_scores_finite_score"),
        ),
        sa.ForeignKeyConstraint(
            ["forecast_record_id"],
            ["forecast_records.id"],
            name=op.f("fk_prediction_scores_forecast_record_id_forecast_records"),
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_prediction_scores_model_version_id_model_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["air_quality_observations.id"],
            name=op.f("fk_prediction_scores_observation_id_air_quality_observations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prediction_scores")),
        sa.UniqueConstraint(
            "forecast_record_id", name=op.f("uq_prediction_scores_forecast_record_id")
        ),
    )
    op.create_index(
        op.f("ix_prediction_scores_model_version_id"),
        "prediction_scores",
        ["model_version_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_prediction_scores_observation_id"),
        "prediction_scores",
        ["observation_id"],
        unique=False,
    )
    op.add_column(
        "model_versions",
        sa.Column(
            "model_details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )


def downgrade():
    # Reviewed ML registry/monitoring schema; no scientific data or scores are seeded.
    op.drop_column("model_versions", "model_details")
    op.drop_index(op.f("ix_prediction_scores_observation_id"), table_name="prediction_scores")
    op.drop_index(op.f("ix_prediction_scores_model_version_id"), table_name="prediction_scores")
    op.drop_table("prediction_scores")
    op.drop_index(
        op.f("ix_model_monitoring_runs_model_version_id"), table_name="model_monitoring_runs"
    )
    op.drop_index(op.f("ix_model_monitoring_runs_evaluated_at"), table_name="model_monitoring_runs")
    op.drop_table("model_monitoring_runs")
