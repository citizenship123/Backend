"""Add the missing document_chunks.embedding column.

The initial migration commented out the pgvector embedding column when the
project moved to JSON-stored embeddings, but never added the JSON column that
replaced it. The model declares `embedding` as JSON, so every INSERT of a chunk
against a migrated database failed with

    UndefinedColumn: column "embedding" of relation "document_chunks" does not exist

which meant document upload — the feature the whole product is built on — was
broken on any database created by `alembic upgrade head`. Development never hit
it because APP_ENV=development builds the schema with Base.metadata.create_all,
which does create the column.

Guarded, so databases already carrying the column (created via create_all, or
with a real pgvector column from an early deploy) are left alone.

Revision ID: d4f5a6b7c8e9
Revises: c3e4f5a6b7d8
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4f5a6b7c8e9"
down_revision: Union[str, None] = "c3e4f5a6b7d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_embedding_column() -> bool:
    columns = sa.inspect(op.get_bind()).get_columns("document_chunks")
    return any(c["name"] == "embedding" for c in columns)


def upgrade() -> None:
    if not _has_embedding_column():
        op.add_column("document_chunks", sa.Column("embedding", sa.JSON(), nullable=True))


def downgrade() -> None:
    if _has_embedding_column():
        op.drop_column("document_chunks", "embedding")
