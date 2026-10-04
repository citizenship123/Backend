"""Allow one answer per question per attempt.

Answers are graded outside any row lock, so the database has to be what stops
two concurrent submissions for the same question from both being stored.

Revision ID: b8d0e2f3a4c5
Revises: a7c9d1e2f3b4
"""

from alembic import op

revision = "b8d0e2f3a4c5"
down_revision = "a7c9d1e2f3b4"
branch_labels = None
depends_on = None

CONSTRAINT_NAME = "uq_quiz_answers_attempt_question"


def upgrade() -> None:
    # The application already refused a second answer, so duplicates are not
    # expected. If any exist the constraint cannot be created; keep the first
    # answer the learner gave, which is the one their score was shown for.
    op.execute("""
        DELETE FROM quiz_answers
        WHERE id NOT IN (
            SELECT MIN(id) FROM quiz_answers GROUP BY attempt_id, question_id
        )
        """)
    op.create_unique_constraint(CONSTRAINT_NAME, "quiz_answers", ["attempt_id", "question_id"])


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT_NAME, "quiz_answers", type_="unique")
