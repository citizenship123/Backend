"""Let a mini-group message carry a file.

Revision ID: d0f2a4b5c6e7
Revises: c9e1f3a4b5d6
"""

import sqlalchemy as sa

from alembic import op

revision = "d0f2a4b5c6e7"
down_revision = "c9e1f3a4b5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("workspace_posts") as posts:
        posts.add_column(sa.Column("document_id", sa.Integer(), nullable=True))
        # The message outlives its file: deleting the document clears the link.
        posts.create_foreign_key(
            "fk_workspace_posts_document",
            "documents",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )
        posts.create_index("ix_workspace_posts_document_id", ["document_id"])


def downgrade() -> None:
    with op.batch_alter_table("workspace_posts") as posts:
        posts.drop_index("ix_workspace_posts_document_id")
        posts.drop_constraint("fk_workspace_posts_document", type_="foreignkey")
        posts.drop_column("document_id")
