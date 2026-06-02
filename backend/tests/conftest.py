"""
Pytest configuration and shared fixtures for quiz system tests.
"""

import os
import sys

# Add backend to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.models.user import User
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.quiz import Quiz, QuizQuestion, QuizAttempt, QuizAnswer


@pytest.fixture(scope="session")
def db_engine():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session(db_engine):
    """Create a fresh database session for each test."""
    connection = db_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(
        bind=connection,
        autocommit=False,
        autoflush=False,
    )
    session = Session()
    
    yield session
    
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def test_user(db_session):
    """Create a test user."""
    user = User(
        email="test@example.com",
        hashed_password="hashed_password",
        full_name="Test User",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_document(db_session, test_user):
    """Create a test document with chunks."""
    document = Document(
        user_id=test_user.id,
        title="Test Document",
        file_path="/path/to/file.pdf",
        status=DocumentStatus.COMPLETED,
        language="en",
    )
    db_session.add(document)
    db_session.commit()
    db_session.refresh(document)

    chunks = [
        DocumentChunk(
            document_id=document.id,
            chunk_index=0,
            content="Machine learning is a subset of artificial intelligence.",
            page_number=1,
            section_title="Introduction",
            language="en",
        ),
        DocumentChunk(
            document_id=document.id,
            chunk_index=1,
            content="Supervised learning uses labeled datasets.",
            page_number=2,
            section_title="Supervised Learning",
            language="en",
        ),
    ]
    for chunk in chunks:
        db_session.add(chunk)
    db_session.commit()

    return document


@pytest.fixture
def test_quiz(db_session, test_user, test_document):
    """Create a test quiz."""
    quiz = Quiz(
        title="Test Quiz",
        difficulty="medium",
        total_questions=2,
        document_ids=str(test_document.id),
    )
    db_session.add(quiz)
    db_session.commit()
    db_session.refresh(quiz)

    questions = [
        QuizQuestion(
            quiz_id=quiz.id,
            question_text="What is ML?",
            question_type="mcq",
            option_a="Machine Learning",
            option_b="Other",
            option_c="Other",
            option_d="Other",
            correct_answer="A",
            difficulty="easy",
            points=1,
        ),
        QuizQuestion(
            quiz_id=quiz.id,
            question_text="What uses labeled data?",
            question_type="mcq",
            option_a="Supervised Learning",
            option_b="Other",
            option_c="Other",
            option_d="Other",
            correct_answer="A",
            difficulty="medium",
            points=2,
        ),
    ]
    for q in questions:
        db_session.add(q)
    db_session.commit()

    return quiz


@pytest.fixture
def test_attempt(db_session, test_user, test_quiz):
    """Create a test attempt."""
    attempt = QuizAttempt(
        user_id=test_user.id,
        quiz_id=test_quiz.id,
        status="in_progress",
        total_points=3,
    )
    db_session.add(attempt)
    db_session.commit()
    db_session.refresh(attempt)
    return attempt


@pytest.fixture
def embedding_service_mock():
    """Create a mock embedding service for testing."""
    from unittest.mock import MagicMock
    mock = MagicMock()
    mock.get_embedding.return_value = [0.1] * 1536  # Mock embedding vector
    return mock
