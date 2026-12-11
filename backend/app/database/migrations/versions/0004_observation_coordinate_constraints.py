"""Enforce observation coordinate bounds and paired nullability.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # Alembic autogeneration does not detect added CHECK constraints reliably.
    for table in ("air_quality_observations", "weather_observations"):
        for suffix, expression in (
            ("latitude", "latitude IS NULL OR latitude BETWEEN -90 AND 90"),
            ("longitude", "longitude IS NULL OR longitude BETWEEN -180 AND 180"),
            ("coordinate_pair", "(latitude IS NULL) = (longitude IS NULL)"),
        ):
            op.create_check_constraint(op.f(f"ck_{table}_{suffix}"), table, expression)


def downgrade():
    for table in ("air_quality_observations", "weather_observations"):
        for suffix in ("latitude", "longitude", "coordinate_pair"):
            op.drop_constraint(op.f(f"ck_{table}_{suffix}"), table, type_="check")
