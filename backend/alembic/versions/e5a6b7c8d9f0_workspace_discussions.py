"""Member-only workspace discussions.

Revision ID: e5a6b7c8d9f0
Revises: d4f5a6b7c8e9
"""

import sqlalchemy as sa

from alembic import op

revision = "e5a6b7c8d9f0"
down_revision = "d4f5a6b7c8e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspace_posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.Integer(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "parent_id", sa.Integer(), sa.ForeignKey("workspace_posts.id", ondelete="CASCADE")
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_workspace_posts_feed", "workspace_posts", ["workspace_id", "parent_id", "id"]
    )
    op.create_index("ix_workspace_posts_parent_id", "workspace_posts", ["parent_id"])


def downgrade() -> None:
    op.drop_table("workspace_posts")
