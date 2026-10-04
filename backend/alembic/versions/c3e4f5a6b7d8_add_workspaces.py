"""Add workspaces: shared study and research groups.

A workspace owns a shared pile of documents. Membership is the access
boundary — documents.workspace_id being set means every member can read that
document, while the uploader stays its owner.

Revision ID: c3e4f5a6b7d8
Revises: b2d3e4f5a6c7
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3e4f5a6b7d8"
down_revision: Union[str, None] = "b2d3e4f5a6c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Each enum is used by exactly one table, so create_table below emits the
    # CREATE TYPE. Creating them here as well would abort with DuplicateObject.
    workspace_visibility = sa.Enum("PRIVATE", "PUBLIC", name="workspacevisibility")
    workspace_role = sa.Enum("OWNER", "ADMIN", "MEMBER", name="workspacerole")

    op.create_table(
        "workspaces",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("uuid", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("visibility", workspace_visibility, nullable=False),
        sa.Column("join_code", sa.String(length=16), nullable=False),
        sa.Column("join_code_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("workspaces", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_workspaces_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_workspaces_uuid"), ["uuid"], unique=True)
        batch_op.create_index(batch_op.f("ix_workspaces_join_code"), ["join_code"], unique=True)
        batch_op.create_index(batch_op.f("ix_workspaces_subject"), ["subject"], unique=False)
        batch_op.create_index(batch_op.f("ix_workspaces_visibility"), ["visibility"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_workspaces_created_by_id"), ["created_by_id"], unique=False
        )

    op.create_table(
        "workspace_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", workspace_role, nullable=False),
        sa.Column("joined_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )
    with op.batch_alter_table("workspace_members", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_workspace_members_id"), ["id"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_workspace_members_workspace_id"), ["workspace_id"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_workspace_members_user_id"), ["user_id"], unique=False)

    # A document with workspace_id set is readable by that workspace's members.
    # ON DELETE SET NULL: deleting a workspace must never delete anyone's upload.
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.Integer(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_documents_workspace_id"), ["workspace_id"], unique=False
        )
        batch_op.create_foreign_key(
            "fk_documents_workspace_id",
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_constraint("fk_documents_workspace_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_documents_workspace_id"))
        batch_op.drop_column("workspace_id")

    op.drop_table("workspace_members")
    op.drop_table("workspaces")

    sa.Enum(name="workspacerole").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="workspacevisibility").drop(op.get_bind(), checkfirst=True)
