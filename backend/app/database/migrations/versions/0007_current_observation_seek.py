"""Indexed per-series current reads; no scientific data changes."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_air_current_seek",
        "air_quality_observations",
        ["series_id", "period_end", "period_start", "revision"],
    )
    op.create_index(
        "ix_weather_current_seek",
        "weather_observations",
        ["series_id", "period_end", "period_start", "revision"],
    )


def downgrade():
    op.drop_index("ix_weather_current_seek", table_name="weather_observations")
    op.drop_index("ix_air_current_seek", table_name="air_quality_observations")
