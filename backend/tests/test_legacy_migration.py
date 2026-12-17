"""Run with MIGRATION_TEST_DATABASE_URL pointing at a disposable PostgreSQL database."""

import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa

from alembic.migration import MigrationContext
from alembic.operations import Operations


@pytest.mark.skipif(not os.getenv("MIGRATION_TEST_DATABASE_URL"), reason="requires PostgreSQL")
def test_initial_migration_adopts_existing_tables_without_losing_rows():
    path = Path(__file__).parents[1] / "alembic/versions/909959fbe6cd_initial_migration.py"
    spec = importlib.util.spec_from_file_location("initial_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine(os.environ["MIGRATION_TEST_DATABASE_URL"])
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                schema = "migration_qa_" + uuid4().hex
                connection.execute(sa.text(f'CREATE SCHEMA "{schema}"'))
                connection.execute(sa.text(f'SET LOCAL search_path TO "{schema}"'))
                with Operations.context(MigrationContext.configure(connection)):
                    migration.upgrade()
                    connection.execute(
                        sa.text(
                            "INSERT INTO quizzes (title, difficulty, passing_score, total_questions, "
                            "language) VALUES ('Keep me', 'EASY', 70, 0, 'en')"
                        )
                    )
                    # Legacy create_all databases have these tables but no Alembic version.
                    migration.upgrade()
                    assert connection.scalar(sa.text("SELECT title FROM quizzes")) == "Keep me"
                    connection.execute(sa.text("ALTER TABLE quizzes DROP COLUMN title"))
                    with pytest.raises(RuntimeError, match="missing required column title"):
                        migration.upgrade()
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
