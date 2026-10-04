"""Persist one-use refresh sessions.

Revision ID: a7c9d1e2f3b4
Revises: f6b7c8d9e0a1
"""

import sqlalchemy as sa

from alembic import op

revision = "a7c9d1e2f3b4"
down_revision = "f6b7c8d9e0a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "refresh_sessions",
        sa.Column("token_hash", sa.String(length=64), primary_key=True),
        sa.Column(
            "user_uuid",
            sa.String(length=36),
            sa.ForeignKey("users.uuid", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_refresh_sessions_user_uuid", "refresh_sessions", ["user_uuid"])
    op.create_index("ix_refresh_sessions_expires_at", "refresh_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_refresh_sessions_expires_at", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_user_uuid", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
