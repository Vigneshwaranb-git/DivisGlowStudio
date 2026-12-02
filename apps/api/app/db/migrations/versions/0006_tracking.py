"""marketing attribution (UTM, referrer, consent-gated ids) on bookings and enquiries

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("bookings", "enquiries"):
        op.add_column(table, sa.Column("tracking", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    for table in ("enquiries", "bookings"):
        op.drop_column(table, "tracking")
