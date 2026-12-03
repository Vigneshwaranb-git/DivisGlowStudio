"""two-factor (TOTP) columns on users

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_secret_enc", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("totp_enabled", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("users", sa.Column("totp_last_step", sa.BigInteger(), nullable=True))
    op.add_column("users", sa.Column("recovery_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    for col in ("recovery_codes", "totp_last_step", "totp_enabled", "totp_secret_enc"):
        op.drop_column("users", col)
