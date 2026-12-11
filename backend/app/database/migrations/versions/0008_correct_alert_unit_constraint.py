"""Repair historical double-encoded concentration units in alert constraints.

Revision ID: 0008
Revises: 0007
"""

from alembic import op
from sqlalchemy import text

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

NAME = "ck_alert_rules_metric_unit_standard"
RULE = (
    "(metric='aqi' AND standard_id IS NOT NULL AND unit='index' AND threshold<=500) OR "
    "(metric='co' AND standard_id IS NULL AND unit='{co}') OR "
    "(metric IN ('pm25','pm10','no2','so2','o3','nh3','pb') "
    "AND standard_id IS NULL AND unit='{particles}')"
)
CANONICAL = {"co": "mg/m\u00b3", "particles": "\u00b5g/m\u00b3"}
LEGACY = {"co": "mg/m\u00c2\u00b3", "particles": "\u00c2\u00b5g/m\u00c2\u00b3"}


def replace_units(source, target):
    op.drop_constraint(op.f(NAME), "alert_rules", type_="check")
    for key in ("co", "particles"):
        op.get_bind().execute(
            text("UPDATE alert_rules SET unit=:target WHERE unit=:source"),
            {"source": source[key], "target": target[key]},
        )
    op.create_check_constraint(op.f(NAME), "alert_rules", RULE.format(**target))


def upgrade():
    replace_units(LEGACY, CANONICAL)


def downgrade():
    replace_units(CANONICAL, LEGACY)
