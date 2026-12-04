"""coupon categories: gift vouchers, referral codes and rewards

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("coupons", sa.Column("category", sa.String(length=12), server_default="coupon", nullable=False))
    op.add_column("coupons", sa.Column("referrer_customer_id", sa.UUID(), nullable=True))
    op.add_column("coupons", sa.Column("note", sa.String(length=200), nullable=True))
    op.create_foreign_key("fk_coupons_referrer_customer_id_customers", "coupons", "customers", ["referrer_customer_id"], ["id"])


def downgrade() -> None:
    op.drop_constraint("fk_coupons_referrer_customer_id_customers", "coupons", type_="foreignkey")
    op.drop_column("coupons", "note")
    op.drop_column("coupons", "referrer_customer_id")
    op.drop_column("coupons", "category")
