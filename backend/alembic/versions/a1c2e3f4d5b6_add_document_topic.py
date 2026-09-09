"""Add user-named topic/collection to documents.

Revision ID: a1c2e3f4d5b6
Revises: 909959fbe6cd
Create Date: 2026-07-02

Historical no-op. This revision originally added documents.topic, but the
initial migration was later regenerated from the models and now creates the
column and its index itself. Running it again aborted `alembic upgrade head`
on a fresh database with DuplicateColumn, and its downgrade collided with the
initial migration's on the way back down.

The upgrade is kept guarded rather than emptied so a database stamped before
that regeneration — which really is missing the column — still gets it.
Dropping the column is left to the initial migration, which owns it now.
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1c2e3f4d5b6"
down_revision: Union[str, None] = "909959fbe6cd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    columns = {c["name"] for c in _inspector().get_columns("documents")}
    if "topic" not in columns:
        op.add_column("documents", sa.Column("topic", sa.String(length=255), nullable=True))

    indexes = {i["name"] for i in _inspector().get_indexes("documents")}
    if "ix_documents_topic" not in indexes:
        op.create_index(op.f("ix_documents_topic"), "documents", ["topic"], unique=False)


def downgrade() -> None:
    """No-op: the initial migration creates and drops documents.topic."""
