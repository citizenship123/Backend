"""Add user-named topic/collection to documents.

Revision ID: a1c2e3f4d5b6
Revises: 909959fbe6cd
Create Date: 2026-07-02
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1c2e3f4d5b6"
down_revision: Union[str, None] = "909959fbe6cd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("topic", sa.String(length=255), nullable=True))
    op.create_index(op.f("ix_documents_topic"), "documents", ["topic"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_documents_topic"), table_name="documents")
    op.drop_column("documents", "topic")
