"""Correct literal percent escaping in the baseline humidity constraint.

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

AIR = "((variable_code IN ('pm25','pm10','no2','so2','o3','nh3','pb') AND canonical_unit = 'µg/m³') OR (variable_code='co' AND canonical_unit='mg/m³'))"
WEATHER = "((variable_code='temperature' AND canonical_unit='°C') OR (variable_code='humidity' AND canonical_unit='%') OR (variable_code='wind_speed' AND canonical_unit='m/s'))"


def upgrade():
    op.drop_constraint(op.f("ck_series_variable_unit"), "series", type_="check")
    op.create_check_constraint(
        op.f("ck_series_variable_unit"),
        "series",
        f"(domain='air_quality' AND {AIR}) OR (domain='weather' AND {WEATHER})",
    )


def downgrade():
    # Keep the corrected domain rule; restoring the known-broken %% rule would
    # invalidate legitimate humidity rows. No schema shape changes in this revision.
    pass
