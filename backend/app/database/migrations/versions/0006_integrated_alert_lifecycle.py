"""Retain deleted alert history and index owned event queries. No data seeds."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("alert_rules", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_alert_events_rule_time", "alert_events", ["rule_id", "triggered_at"])


def downgrade():
    op.drop_index("ix_alert_events_rule_time", table_name="alert_events")
    op.drop_column("alert_rules", "deleted_at")
