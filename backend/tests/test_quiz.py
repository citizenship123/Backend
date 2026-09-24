"""
Comprehensive tests for the Quiz Generation System.

Tests cover:
- Quiz generation with various configurations
- Question validation and duplicate detection
- Answer evaluation (MCQ, True/False, Short Answer)
- Quiz attempts and completion
- Adaptive difficulty
- Statistics and history
"""

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.quiz import (
    QuestionType,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
)
from app.models.user import User
from app.schemas.quiz import (
    AdaptiveQuizConfig,
    AdaptiveQuizState,
    QuizGenerateRequest,
)
from app.services.quiz import GeneratedQuestion, QuizGenerationContext, QuizService

# === Test Fixtures ===


@pytest.fixture
def test_engine():
    """Create in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture
def test_db(test_engine):
    """Create test database session."""
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def test_user(test_db):
    """Create test user."""
    user = User(
        email="test@example.com",
        hashed_password="hashed_password",
        full_name="Test User",
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture
def test_document(test_db, test_user):
    """Create test document with chunks."""
    document = Document(
        user_id=test_user.id,
        original_filename="test.pdf",
        stored_filename="test.pdf",
        file_type="pdf",
        file_size=1024,
        title="Test Document",
        storage_path="/path/to/file.pdf",
        status=DocumentStatus.COMPLETED,
        language="en",
    )
    test_db.add(document)
    test_db.commit()
    test_db.refresh(document)

    # Create chunks
    chunks = [
        DocumentChunk(
            document_id=document.id,
            chunk_index=0,
            content="Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed.",
            page_number=1,
            section_title="Introduction",
        ),
        DocumentChunk(
            document_id=document.id,
            chunk_index=1,
            content="Supervised learning uses labeled datasets to train algorithms. The model learns to map inputs to outputs based on example input-output pairs.",
            page_number=2,
            section_title="Supervised Learning",
        ),
        DocumentChunk(
            document_id=document.id,
            chunk_index=2,
            content="Unsupervised learning works with unlabeled data, finding hidden patterns or intrinsic structures in input data without predefined labels.",
            page_number=3,
            section_title="Unsupervised Learning",
        ),
    ]
    for chunk in chunks:
        test_db.add(chunk)
    test_db.commit()

    return document


@pytest.fixture
def mock_embedding_service():
    """Create mock embedding service."""
    mock = MagicMock()
    mock.generate_embedding.return_value = [0.1] * 1536  # Mock embedding vector
    return mock


@pytest.fixture
def mock_retrieval_service(test_db, test_document):
    """Create mock retrieval service."""
    mock = MagicMock()

    def mock_retrieve(query, user_id, k=5, document_ids=None, languages=None):
        chunks = (
            test_db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == test_document.id)
            .limit(k)
            .all()
        )
        results = []
        for i, chunk in enumerate(chunks):
            results.append(
                type(
                    "RetrievalResult",
                    (),
                    {
                        "chunk_id": chunk.id,
                        "document_id": chunk.document_id,
                        "content": chunk.content,
                        "score": 0.9 - i * 0.1,
                        "page_number": chunk.page_number,
                        "section_title": chunk.section_title,
                        "language": chunk.language,
                        "metadata": {},
                    },
                )
            )
        metrics = type("RetrievalMetrics", (), {"total_candidates": len(results)})()
        return results, metrics

    mock.retrieve = mock_retrieve
    return mock


@pytest.fixture
def quiz_service(test_db, mock_embedding_service, mock_retrieval_service):
    """Create quiz service instance."""
    with patch("openai.OpenAI") as mock_openai:
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_openai.return_value = mock_client

        # Create service
        service = QuizService(
            db=test_db,
            embedding_service=mock_embedding_service,
            retrieval_service=mock_retrieval_service,
        )
        service.api_key = None
        yield service


# === Quiz Generation Tests ===


class TestQuizGeneration:
    """Tests for quiz generation functionality."""

    @pytest.mark.parametrize(
        "options, valid",
        [
            (None, False),
            ({"A": "Yes", "B": "No"}, False),
            ({"A": "One", "B": "Two", "C": "Three", "D": "Four"}, True),
        ],
    )
    def test_mcq_requires_visible_choices(self, quiz_service, options, valid):
        question = quiz_service._parse_generated_question(
            {
                "question_text": "Choose one",
                "question_type": "multiple_choice",
                "correct_answer": "A",
                "options": options,
            },
            chunks=[],
            documents=[],
            context=QuizGenerationContext(),
        )
        assert (question is not None) is valid

    def test_generate_quiz_basic(self, quiz_service, test_user, test_document):
        """Test basic quiz generation."""
        with patch.object(quiz_service, "_generate_questions_with_ai") as mock_create:
            # Mock GPT-4o response
            mock_response = MagicMock()
            mock_response.choices[0].message.content = json.dumps(
                {
                    "questions": [
                        {
                            "question_text": "What is machine learning?",
                            "question_type": "short_answer",
                            "correct_answer": "A subset of AI that learns from experience",
                            "explanation": "According to [1], machine learning is a subset of artificial intelligence.",
                            "difficulty": "easy",
                            "citation_index": 1,
                        },
                        {
                            "question_text": "What type of learning uses labeled data?",
                            "question_type": "multiple_choice",
                            "options": {
                                "A": "Supervised learning",
                                "B": "Unsupervised learning",
                                "C": "Reinforcement learning",
                                "D": "Deep learning",
                            },
                            "correct_answer": "A",
                            "explanation": "According to [2], supervised learning uses labeled datasets.",
                            "difficulty": "medium",
                            "citation_index": 2,
                        },
                    ]
                }
            )
            mock_create.return_value = []

            # Generate quiz
            quiz = quiz_service.generate_quiz(
                user_id=test_user.id,
                document_ids=[test_document.id],
                num_questions=2,
                difficulty=QuizDifficulty.MEDIUM,
                question_types=[QuestionType.MCQ, QuestionType.SHORT_ANSWER],
                language="en",
            )

            # Assertions
            assert quiz is not None
            assert quiz.title is not None
            assert quiz.total_questions == 2
            assert quiz.difficulty == QuizDifficulty.MEDIUM
            assert quiz.language == "en"

    def test_generate_quiz_with_topic(self, quiz_service, test_user, test_document):
        """Test quiz generation with specific topic."""
        with patch.object(quiz_service, "_generate_questions_with_ai") as mock_create:
            mock_response = MagicMock()
            mock_response.choices[0].message.content = json.dumps(
                {
                    "questions": [
                        {
                            "question_text": "What is supervised learning?",
                            "question_type": "short_answer",
                            "correct_answer": "Learning with labeled data",
                            "explanation": "Supervised learning uses labeled datasets [2].",
                            "difficulty": "medium",
                            "citation_index": 2,
                        },
                    ]
                }
            )
            mock_create.return_value = []

            quiz = quiz_service.generate_quiz(
                user_id=test_user.id,
                document_ids=[test_document.id],
                num_questions=1,
                topic="Supervised Learning",
            )

            assert quiz.topic == "Supervised Learning"
            assert "Supervised Learning" in quiz.title

    def test_generate_quiz_adaptive(self, quiz_service, test_user, test_document):
        """Test adaptive quiz generation."""
        with patch.object(quiz_service, "_generate_questions_with_ai") as mock_create:
            mock_response = MagicMock()
            mock_response.choices[0].message.content = json.dumps(
                {
                    "questions": [
                        {
                            "question_text": "Simple question?",
                            "question_type": "true_false",
                            "correct_answer": "true",
                            "explanation": "Basic fact [1].",
                            "difficulty": "easy",
                            "citation_index": 1,
                        },
                        {
                            "question_text": "Medium question?",
                            "question_type": "multiple_choice",
                            "options": {"A": "A", "B": "B", "C": "C", "D": "D"},
                            "correct_answer": "B",
                            "explanation": "Medium difficulty [2].",
                            "difficulty": "medium",
                            "citation_index": 2,
                        },
                        {
                            "question_text": "Hard question?",
                            "question_type": "short_answer",
                            "correct_answer": "Complex answer",
                            "explanation": "Advanced concept [3].",
                            "difficulty": "hard",
                            "citation_index": 3,
                        },
                    ]
                }
            )
            mock_create.return_value = []

            quiz = quiz_service.generate_quiz(
                user_id=test_user.id,
                document_ids=[test_document.id],
                num_questions=3,
                adaptive=True,
            )

            assert quiz.total_questions == 3
            assert len(quiz.questions) == 3


# === Duplicate Detection Tests ===


class TestDuplicateDetection:
    """Tests for duplicate question detection."""

    def test_semantic_hash_generation(self, quiz_service):
        """Test semantic hash generation."""
        text1 = "What is machine learning?"
        text2 = "What is machine learning?"
        text3 = "Define artificial intelligence"

        hash1 = quiz_service._generate_semantic_hash(text1)
        hash2 = quiz_service._generate_semantic_hash(text2)
        hash3 = quiz_service._generate_semantic_hash(text3)

        assert hash1 == hash2  # Same text should have same hash
        assert hash1 != hash3  # Different text should have different hash

    def test_text_similarity_calculation(self, quiz_service):
        """Test text similarity calculation."""
        text1 = "What is machine learning and how does it work?"
        text2 = "What is machine learning and how does it work?"
        text3 = "Define artificial intelligence"

        similarity_same = quiz_service._calculate_text_similarity(text1, text2)
        similarity_different = quiz_service._calculate_text_similarity(text1, text3)

        assert similarity_same == 1.0  # Identical texts
        assert similarity_different < 1.0  # Different texts

    def test_duplicate_detection_in_context(self, quiz_service):
        """Test duplicate detection within generation context."""
        context = QuizGenerationContext()

        question1 = GeneratedQuestion(
            question_text="What is machine learning?",
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer="A subset of AI",
            explanation="ML is a subset of AI",
            semantic_hash="hash1",
        )

        question2 = GeneratedQuestion(
            question_text="What is machine learning?",  # Duplicate
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer="A subset of AI",
            explanation="ML is a subset of AI",
            semantic_hash="hash1",  # Same hash
        )

        question3 = GeneratedQuestion(
            question_text="What is AI?",  # Different
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer="Artificial Intelligence",
            explanation="AI is...",
            semantic_hash="hash2",
        )

        # First question should not be duplicate
        assert not quiz_service._is_duplicate_question(question1, context)

        # Second question should be duplicate (same hash)
        assert quiz_service._is_duplicate_question(question2, context)

        # Third question should not be duplicate
        assert not quiz_service._is_duplicate_question(question3, context)


# === Answer Evaluation Tests ===


class TestAnswerEvaluation:
    """Tests for answer evaluation."""

    def test_legacy_optionless_boolean_mcq(self, quiz_service):
        question = QuizQuestion(
            quiz_id=1,
            question_text="Is the child's variable changed?",
            question_type=QuestionType.MCQ,
            correct_answer="false",
            difficulty=QuizDifficulty.MEDIUM,
            points=1,
        )
        assert quiz_service._evaluate_answer(question, "false")[0] is True
        assert quiz_service._evaluate_answer(question, "true")[0] is False

    def test_evaluate_mcq_answer(self, quiz_service, test_db, test_user):
        """Test MCQ answer evaluation."""
        # Create quiz question
        question = QuizQuestion(
            quiz_id=1,
            question_text="What is ML?",
            question_type=QuestionType.MCQ,
            option_a="Machine Learning",
            option_b="Manual Labor",
            option_c="Mathematical Logic",
            option_d="Memory Location",
            correct_answer="A",
            explanation="ML stands for Machine Learning",
            difficulty=QuizDifficulty.EASY,
            points=1,
        )

        # Test correct answer
        is_correct, feedback, confidence = quiz_service._evaluate_answer(
            question=question,
            user_answer="A",
        )
        assert is_correct is True
        assert confidence == 1.0

        # Test incorrect answer
        is_correct, feedback, confidence = quiz_service._evaluate_answer(
            question=question,
            user_answer="B",
        )
        assert is_correct is False
        assert confidence == 0.95

    def test_evaluate_true_false_answer(self, quiz_service, test_db):
        """Test True/False answer evaluation."""
        question = QuizQuestion(
            quiz_id=1,
            question_text="ML is a subset of AI",
            question_type=QuestionType.TRUE_FALSE,
            correct_answer="true",
            explanation="ML is indeed a subset of AI",
            difficulty=QuizDifficulty.EASY,
            points=1,
        )

        # Test correct answer
        is_correct, feedback, confidence = quiz_service._evaluate_answer(
            question=question,
            user_answer="true",
        )
        assert is_correct is True

        # Test incorrect answer
        is_correct, feedback, confidence = quiz_service._evaluate_answer(
            question=question,
            user_answer="false",
        )
        assert is_correct is False

    def test_evaluate_short_answer_with_ai(self, quiz_service, test_db):
        """Test short answer evaluation with AI."""
        question = QuizQuestion(
            quiz_id=1,
            question_text="What is machine learning?",
            question_type=QuestionType.SHORT_ANSWER,
            correct_answer="A subset of AI that learns from data",
            explanation="ML learns from experience",
            difficulty=QuizDifficulty.MEDIUM,
            points=2,
        )

        with patch.object(
            quiz_service,
            "_evaluate_short_answer",
            return_value=(True, "The answer captures the key concept of ML.", 0.9),
        ):
            is_correct, feedback, confidence = quiz_service._evaluate_answer(
                question=question,
                user_answer="ML is AI that learns from data",
            )

            assert is_correct is True
            assert confidence == 0.9
            assert feedback is not None


# === Quiz Attempt Tests ===


class TestQuizAttempts:
    """Tests for quiz attempt functionality."""

    def test_start_attempt(self, quiz_service, test_db, test_user, test_document):
        """Test starting a quiz attempt."""
        # Create quiz
        quiz = Quiz(
            title="Test Quiz",
            difficulty=QuizDifficulty.MEDIUM,
            total_questions=2,
            document_ids=str(test_document.id),
        )
        test_db.add(quiz)
        test_db.commit()
        test_db.refresh(quiz)

        # Start attempt
        attempt = quiz_service.start_attempt(
            user_id=test_user.id,
            quiz_id=quiz.id,
        )

        assert attempt is not None
        assert attempt.user_id == test_user.id
        assert attempt.quiz_id == quiz.id
        assert attempt.status == "in_progress"

    def test_submit_answer(self, quiz_service, test_db, test_user, test_document):
        """Test submitting an answer."""
        # Create quiz and attempt
        quiz = Quiz(
            title="Test Quiz",
            difficulty=QuizDifficulty.MEDIUM,
            total_questions=1,
            document_ids=str(test_document.id),
        )
        test_db.add(quiz)
        test_db.commit()
        test_db.refresh(quiz)

        question = QuizQuestion(
            quiz_id=quiz.id,
            question_text="What is ML?",
            question_type=QuestionType.MCQ,
            option_a="Machine Learning",
            option_b="Other",
            option_c="Other",
            option_d="Other",
            correct_answer="A",
            difficulty=QuizDifficulty.EASY,
            points=1,
        )
        test_db.add(question)
        test_db.commit()
        test_db.refresh(question)

        attempt = quiz_service.start_attempt(test_user.id, quiz.id)

        # Submit answer
        answer_data = type("obj", (object,), {"answer": "A"})()
        result = quiz_service.submit_answer(
            user_id=test_user.id,
            attempt_id=attempt.id,
            question_id=question.id,
            answer_data=answer_data,
        )

        assert result["is_correct"] is True
        assert result["answer"].is_correct is True
        assert result["answer"].points_earned == 1
        assert result["attempt_completed"] is True  # All questions answered

    def test_attempt_completion(self, quiz_service, test_db, test_user, test_document):
        """Test attempt completion calculation."""
        # Create quiz with 2 questions
        quiz = Quiz(
            title="Test Quiz",
            difficulty=QuizDifficulty.MEDIUM,
            total_questions=2,
            document_ids=str(test_document.id),
        )
        test_db.add(quiz)
        test_db.commit()
        test_db.refresh(quiz)

        questions = [
            QuizQuestion(
                quiz_id=quiz.id,
                question_text=f"Question {i+1}",
                question_type=QuestionType.MCQ,
                option_a="A",
                option_b="B",
                option_c="C",
                option_d="D",
                correct_answer="A",
                difficulty=QuizDifficulty.EASY,
                points=1,
            )
            for i in range(2)
        ]
        for q in questions:
            test_db.add(q)
        test_db.commit()

        attempt = quiz_service.start_attempt(test_user.id, quiz.id)

        # Submit answers
        for q in questions:
            answer_data = type("obj", (object,), {"answer": "A"})()
            quiz_service.submit_answer(
                user_id=test_user.id,
                attempt_id=attempt.id,
                question_id=q.id,
                answer_data=answer_data,
            )
            if q is questions[0]:
                with pytest.raises(HTTPException) as exc:
                    quiz_service.submit_answer(
                        user_id=test_user.id,
                        attempt_id=attempt.id,
                        question_id=q.id,
                        answer_data=type("obj", (object,), {"answer": "B"})(),
                    )
                assert exc.value.status_code == 409

        # Refresh attempt
        test_db.refresh(attempt)

        assert attempt.status == "completed"
        assert attempt.completed_at is not None
        assert attempt.score == 100.0  # All correct
        assert attempt.earned_points == 2


# === Adaptive Difficulty Tests ===


class TestAdaptiveDifficulty:
    """Tests for adaptive difficulty functionality."""

    def test_adjust_difficulty_increase(self, quiz_service):
        """Test difficulty increase based on performance."""
        config = AdaptiveQuizConfig(
            performance_threshold_high=0.8,
            performance_threshold_low=0.5,
        )

        state = AdaptiveQuizState(
            current_difficulty=QuizDifficulty.EASY,
            questions_answered=4,
            correct_answers=4,
            consecutive_correct=4,
            consecutive_incorrect=0,
        )

        new_difficulty = quiz_service._adjust_difficulty(state, config)
        assert new_difficulty == QuizDifficulty.MEDIUM

    def test_adjust_difficulty_decrease(self, quiz_service):
        """Test difficulty decrease based on performance."""
        config = AdaptiveQuizConfig(
            performance_threshold_high=0.8,
            performance_threshold_low=0.5,
        )

        state = AdaptiveQuizState(
            current_difficulty=QuizDifficulty.HARD,
            questions_answered=4,
            correct_answers=1,
            consecutive_correct=0,
            consecutive_incorrect=4,
        )

        new_difficulty = quiz_service._adjust_difficulty(state, config)
        assert new_difficulty == QuizDifficulty.MEDIUM

    def test_adjust_difficulty_maintain(self, quiz_service):
        """Test difficulty maintained when performance is moderate."""
        config = AdaptiveQuizConfig(
            performance_threshold_high=0.8,
            performance_threshold_low=0.5,
        )

        state = AdaptiveQuizState(
            current_difficulty=QuizDifficulty.MEDIUM,
            questions_answered=4,
            correct_answers=2,
            consecutive_correct=1,
            consecutive_incorrect=1,
        )

        new_difficulty = quiz_service._adjust_difficulty(state, config)
        assert new_difficulty == QuizDifficulty.MEDIUM


# === Statistics Tests ===


class TestQuizStatistics:
    """Tests for quiz statistics functionality."""

    def test_get_quiz_statistics(self, quiz_service, test_db, test_user, test_document):
        """Test quiz statistics calculation."""
        # Create quiz
        quiz = Quiz(
            title="Test Quiz",
            difficulty=QuizDifficulty.MEDIUM,
            total_questions=2,
            document_ids=str(test_document.id),
        )
        test_db.add(quiz)
        test_db.commit()
        test_db.refresh(quiz)

        # Create questions
        questions = [
            QuizQuestion(
                quiz_id=quiz.id,
                question_text=f"Question {i+1}",
                question_type=QuestionType.MCQ,
                option_a="A",
                option_b="B",
                option_c="C",
                option_d="D",
                correct_answer="A",
                difficulty=QuizDifficulty.MEDIUM,
                points=1,
            )
            for i in range(2)
        ]
        for q in questions:
            test_db.add(q)
        test_db.commit()

        # Create attempts with different scores
        for score in [80.0, 60.0, 100.0]:
            attempt = QuizAttempt(
                user_id=test_user.id,
                quiz_id=quiz.id,
                status="completed",
                total_points=2,
                earned_points=int(score / 50),
                score=score,
                completed_at=datetime.now(timezone.utc),
            )
            test_db.add(attempt)
        test_db.commit()

        # Get statistics
        stats = quiz_service.get_quiz_statistics(quiz.id)

        assert stats["quiz_id"] == quiz.id
        assert stats["title"] == quiz.title
        assert stats["total_attempts"] == 3
        assert stats["average_score"] > 0
        assert stats["pass_rate"] >= 0


# === History Tests ===


class TestQuizHistory:
    """Tests for quiz history functionality."""

    def test_get_user_quiz_history(self, quiz_service, test_db, test_user, test_document):
        """Test user quiz history retrieval."""
        # Create quiz and attempts
        quiz = Quiz(
            title="Test Quiz",
            difficulty=QuizDifficulty.MEDIUM,
            total_questions=1,
            document_ids=str(test_document.id),
        )
        test_db.add(quiz)
        test_db.commit()

        attempts = [
            QuizAttempt(
                user_id=test_user.id,
                quiz_id=quiz.id,
                status="completed",
                total_points=1,
                earned_points=1,
                score=100.0,
                completed_at=datetime.now(timezone.utc),
            )
            for _ in range(3)
        ]
        for attempt in attempts:
            test_db.add(attempt)
        test_db.commit()

        # Get history
        history = quiz_service.get_user_quiz_history(test_user.id)

        assert history["total"] == 3
        assert history["best_score"] == 100.0
        assert history["average_score"] == 100.0
        assert len(history["attempts"]) == 3
