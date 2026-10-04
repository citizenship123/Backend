"""Answer #ilmai messages inline instead of in separate AI threads.

An AI reply now sits in the same mini-group as the message it answers and
points at it through reply_to_id. Messages that call the AI are flagged with
asks_ai, which also feeds the group's shared AI panel.

Existing AI threads are flattened into the mini-group they were started in:
the thread's opening message and every follow-up become ordinary messages
there, and each AI reply is linked to the message it answered.

Revision ID: c9e1f3a4b5d6
Revises: b8d0e2f3a4c5
"""

import sqlalchemy as sa

from alembic import op

revision = "c9e1f3a4b5d6"
down_revision = "b8d0e2f3a4c5"
branch_labels = None
depends_on = None

AI_THREADS = "SELECT id FROM workspace_posts WHERE kind = 'ai_thread'"


def upgrade() -> None:
    with op.batch_alter_table("workspace_posts") as posts:
        posts.add_column(
            sa.Column("asks_ai", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        posts.add_column(sa.Column("reply_to_id", sa.Integer(), nullable=True))
        posts.create_foreign_key(
            "fk_workspace_posts_reply_to",
            "workspace_posts",
            ["reply_to_id"],
            ["id"],
            ondelete="SET NULL",
        )
        posts.create_index("ix_workspace_posts_reply_to_id", ["reply_to_id"])

    # 1. Link each AI reply inside a thread to the message it answered: the
    #    latest human message before it in that thread, or else the message
    #    that opened the thread. Must run before the thread is flattened.
    op.execute(f"""
        UPDATE workspace_posts
        SET reply_to_id = COALESCE(
            (
                SELECT MAX(asked.id)
                FROM workspace_posts AS asked
                WHERE asked.parent_id = workspace_posts.parent_id
                  AND asked.id < workspace_posts.id
                  AND asked.kind NOT IN ('ai', 'ai_error')
            ),
            workspace_posts.parent_id
        )
        WHERE kind IN ('ai', 'ai_error') AND parent_id IN ({AI_THREADS})
        """)
    # 2. Move everything in a thread up into the thread's mini-group.
    op.execute(f"""
        UPDATE workspace_posts
        SET parent_id = (
            SELECT thread.parent_id
            FROM workspace_posts AS thread
            WHERE thread.id = workspace_posts.parent_id
        )
        WHERE parent_id IN ({AI_THREADS})
        """)
    # 3. The thread's opening message becomes an ordinary message.
    op.execute("UPDATE workspace_posts SET kind = 'update' WHERE kind = 'ai_thread'")
    # 4. Flag every message that received an AI reply as an AI question.
    op.execute("""
        UPDATE workspace_posts
        SET asks_ai = TRUE
        WHERE id IN (
            SELECT reply_to_id FROM workspace_posts WHERE reply_to_id IS NOT NULL
        )
        """)


def downgrade() -> None:
    # The flattened threads are not rebuilt: the messages stay in their
    # mini-group as ordinary messages, and the reply links are dropped.
    with op.batch_alter_table("workspace_posts") as posts:
        posts.drop_index("ix_workspace_posts_reply_to_id")
        posts.drop_constraint("fk_workspace_posts_reply_to", type_="foreignkey")
        posts.drop_column("reply_to_id")
        posts.drop_column("asks_ai")
