"""
Quiz system models for testing knowledge and generating questions.
"""

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from .document import Document
    from .user import User


class QuizDifficulty(str, Enum):
    """Quiz difficulty levels."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuestionType(str, Enum):
    """Question type enumeration."""

    MCQ = "mcq"  # Multiple Choice Question
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"
    FILL_BLANK = "fill_blank"


class Quiz(Base):
    """Quiz template/model generated from documents."""

    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Configuration
    difficulty: Mapped[QuizDifficulty] = mapped_column(
        SQLEnum(QuizDifficulty), default=QuizDifficulty.MEDIUM, nullable=False
    )
    time_limit_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    passing_score: Mapped[float] = mapped_column(Float, default=70.0)  # Percentage

    # Source documents (can be multiple)
    document_ids: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )  # Comma-separated document IDs

    # Questions count
    total_questions: Mapped[int] = mapped_column(Integer, default=0)

    # Metadata
    language: Mapped[str] = mapped_column(String(10), default="en")
    topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    questions: Mapped[list["QuizQuestion"]] = relationship(
        "QuizQuestion", back_populates="quiz", cascade="all, delete-orphan"
    )
    attempts: Mapped[list["QuizAttempt"]] = relationship(
        "QuizAttempt", back_populates="quiz", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Quiz(id={self.id}, title={self.title})>"

    @property
    def average_score(self) -> Optional[float]:
        """Calculate average score from all attempts."""
        if not self.attempts:
            return None
        completed = [a for a in self.attempts if a.completed_at]
        if not completed:
            return None
        return sum(a.score for a in completed) / len(completed)


class QuizQuestion(Base):
    """Individual quiz question."""

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    quiz_id: Mapped[int] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Question content
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[QuestionType] = mapped_column(SQLEnum(QuestionType), nullable=False)

    # Options (for MCQ and True/False)
    option_a: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    option_b: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    option_c: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    option_d: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Correct answer(s)
    correct_answer: Mapped[str] = mapped_column(String(500), nullable=False)
    # For MCQ: "A", "B", "C", "D" or multiple like "A,C"
    # For True/False: "true" or "false"
    # For short answer: the expected answer text

    # Explanation
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Source reference
    source_chunk_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    difficulty: Mapped[QuizDifficulty] = mapped_column(
        SQLEnum(QuizDifficulty), default=QuizDifficulty.MEDIUM
    )
    points: Mapped[int] = mapped_column(Integer, default=1)
    order_index: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="questions")
    answers: Mapped[list["QuizAnswer"]] = relationship(
        "QuizAnswer", back_populates="question", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<QuizQuestion(id={self.id}, type={self.question_type})>"

    @property
    def options(self) -> dict[str, Optional[str]]:
        """Get options as a dictionary."""
        return {"A": self.option_a, "B": self.option_b, "C": self.option_c, "D": self.option_d}

    @property
    def is_true_false(self) -> bool:
        """Keep legacy boolean MCQs usable without disclosing their answer."""
        return self.question_type == QuestionType.TRUE_FALSE or (
            not any(self.options.values()) and self.correct_answer.lower() in {"true", "false"}
        )


class QuizAttempt(Base):
    """User's attempt at a quiz."""

    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quiz_id: Mapped[int] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Attempt status
    status: Mapped[str] = mapped_column(
        String(20), default="in_progress"
    )  # in_progress, completed, abandoned

    # Scoring
    total_points: Mapped[int] = mapped_column(Integer, default=0)
    earned_points: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0.0)  # Percentage

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="quiz_attempts")
    quiz: Mapped["Quiz"] = relationship("Quiz", back_populates="attempts")
    answers: Mapped[list["QuizAnswer"]] = relationship(
        "QuizAnswer", back_populates="attempt", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<QuizAttempt(id={self.id}, user_id={self.user_id}, score={self.score})>"

    @property
    def time_spent_seconds(self) -> Optional[int]:
        """Calculate time spent on attempt."""
        if self.completed_at:
            return int((self.completed_at - self.started_at).total_seconds())
        return None

    @property
    def passed(self) -> bool:
        """Check if attempt passed."""
        return self.score >= self.quiz.passing_score


class QuizAnswer(Base):
    """User's answer to a quiz question."""

    __tablename__ = "quiz_answers"
    # One answer per question per attempt. Grading runs outside any row lock,
    # so this is what stops two concurrent submissions from both being stored.
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_quiz_answers_attempt_question"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Answer content
    answer_text: Mapped[str] = mapped_column(String(500), nullable=False)
    # For MCQ: "A", "B", "C", "D"
    # For True/False: "true" or "false"
    # For short answer: user's text

    # Evaluation
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    points_earned: Mapped[int] = mapped_column(Integer, default=0)

    # AI evaluation for short answers
    ai_feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Timestamps
    answered_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    attempt: Mapped["QuizAttempt"] = relationship("QuizAttempt", back_populates="answers")
    question: Mapped["QuizQuestion"] = relationship("QuizQuestion", back_populates="answers")

    def __repr__(self) -> str:
        return f"<QuizAnswer(id={self.id}, question_id={self.question_id})>"
