"""booking ref sequence and lookup indexes

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE IF NOT EXISTS booking_ref_seq START 1")
    op.create_index("ix_bookings_service_date", "bookings", ["service_id", "event_date"])
    op.create_index("ix_bookings_class_batch_id", "bookings", ["class_batch_id"])


def downgrade() -> None:
    op.drop_index("ix_bookings_class_batch_id", table_name="bookings")
    op.drop_index("ix_bookings_service_date", table_name="bookings")
    op.execute("DROP SEQUENCE IF EXISTS booking_ref_seq")
