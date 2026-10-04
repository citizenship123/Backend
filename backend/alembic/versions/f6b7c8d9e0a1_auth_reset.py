"""Track auth revocation and password reset throttling.

Revision ID: f6b7c8d9e0a1
Revises: e5a6b7c8d9f0
"""

import sqlalchemy as sa

from alembic import op

revision = "f6b7c8d9e0a1"
down_revision = "e5a6b7c8d9f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("auth_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("password_reset_sent_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "password_reset_sent_at")
    op.drop_column("users", "auth_version")
