"""
Pydantic schemas for quiz system request/response validation.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class QuizDifficulty(str, Enum):
    """Quiz difficulty levels."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuestionType(str, Enum):
    """Question type enumeration."""

    MCQ = "mcq"
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"
    FILL_BLANK = "fill_blank"


# === Quiz Generation Schemas ===


class QuizGenerateRequest(BaseModel):
    """Request schema for generating a quiz."""

    document_ids: List[int] = Field(
        ..., min_length=1, description="List of document IDs to base quiz on"
    )
    num_questions: int = Field(
        default=5, ge=1, le=20, description="Number of questions to generate"
    )
    difficulty: QuizDifficulty = Field(
        default=QuizDifficulty.MEDIUM, description="Quiz difficulty level"
    )
    question_types: List[QuestionType] = Field(
        default=[QuestionType.MCQ, QuestionType.SHORT_ANSWER],
        description="Types of questions to include",
    )
    topic: Optional[str] = Field(
        default=None, max_length=255, description="Specific topic to focus on"
    )
    language: str = Field(default="en", max_length=10, description="Language code")
    time_limit_minutes: Optional[int] = Field(
        default=None, ge=5, le=120, description="Time limit in minutes"
    )
    adaptive_difficulty: bool = Field(
        default=False, description="Enable adaptive difficulty scaling"
    )

    @field_validator("question_types")
    @classmethod
    def validate_question_types(cls, v):
        """Ensure at least one question type is selected."""
        if not v:
            raise ValueError("At least one question type must be selected")
        return v


class QuizGenerateResponse(BaseModel):
    """Response schema after quiz generation."""

    id: int
    title: str
    description: Optional[str]
    difficulty: QuizDifficulty
    total_questions: int
    language: str
    topic: Optional[str]
    time_limit_minutes: Optional[int]
    passing_score: float
    created_at: datetime
    questions: List["QuizQuestionResponse"]

    model_config = {"from_attributes": True}


# === Quiz Schemas ===


class QuizCreate(BaseModel):
    """Schema for creating a quiz manually."""

    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=1000)
    difficulty: QuizDifficulty = Field(default=QuizDifficulty.MEDIUM)
    time_limit_minutes: Optional[int] = Field(default=None, ge=5, le=120)
    passing_score: float = Field(default=70.0, ge=0, le=100)
    language: str = Field(default="en", max_length=10)
    topic: Optional[str] = Field(default=None, max_length=255)


class QuizUpdate(BaseModel):
    """Schema for updating a quiz."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[Optional[str]] = Field(default=None, max_length=1000)
    difficulty: Optional[QuizDifficulty] = Field(default=None)
    time_limit_minutes: Optional[Optional[int]] = Field(default=None, ge=5, le=120)
    passing_score: Optional[float] = Field(default=None, ge=0, le=100)
    topic: Optional[Optional[str]] = Field(default=None, max_length=255)


class QuizQuestionCreate(BaseModel):
    """Schema for creating a quiz question."""

    question_text: str = Field(..., min_length=1, max_length=2000)
    question_type: QuestionType
    option_a: Optional[str] = Field(default=None, max_length=500)
    option_b: Optional[str] = Field(default=None, max_length=500)
    option_c: Optional[str] = Field(default=None, max_length=500)
    option_d: Optional[str] = Field(default=None, max_length=500)
    correct_answer: str = Field(..., max_length=500)
    explanation: Optional[str] = Field(default=None, max_length=2000)
    difficulty: QuizDifficulty = Field(default=QuizDifficulty.MEDIUM)
    points: int = Field(default=1, ge=1, le=10)


class QuizQuestionResponse(BaseModel):
    """Response schema for quiz questions."""

    id: int
    quiz_id: int
    question_text: str
    question_type: QuestionType
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    is_true_false: bool
    source_chunk_id: Optional[int] = None
    source_page: Optional[int] = None
    difficulty: QuizDifficulty
    points: int
    order_index: int
    created_at: datetime

    model_config = {"from_attributes": True}


class QuizQuestionWithCitationResponse(BaseModel):
    """Extended question response with citation details."""

    id: int
    quiz_id: int
    question_text: str
    question_type: QuestionType
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    is_true_false: bool
    difficulty: QuizDifficulty
    points: int
    order_index: int
    # Citation details
    citation: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


class QuizResponse(BaseModel):
    """Response schema for quiz details."""

    id: int
    title: str
    description: Optional[str]
    difficulty: QuizDifficulty
    time_limit_minutes: Optional[int]
    passing_score: float
    document_ids: Optional[str]
    total_questions: int
    language: str
    topic: Optional[str]
    created_at: datetime
    updated_at: datetime
    average_score: Optional[float] = None
    questions: List[QuizQuestionResponse] = []

    model_config = {"from_attributes": True}


class QuizListResponse(BaseModel):
    """Response schema for listing quizzes."""

    quizzes: List[QuizResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


# === Quiz Attempt Schemas ===


class QuizAttemptCreate(BaseModel):
    """Schema for starting a quiz attempt."""

    quiz_id: int


class QuizAttemptResponse(BaseModel):
    """Response schema for quiz attempt."""

    id: int
    user_id: int
    quiz_id: int
    status: str
    total_points: int
    earned_points: int
    score: float
    started_at: datetime
    completed_at: Optional[datetime] = None
    time_spent_seconds: Optional[int] = None
    passed: bool = False

    model_config = {"from_attributes": True}


class QuizAttemptDetailResponse(BaseModel):
    """Detailed response for quiz attempt with all answers."""

    id: int
    user_id: int
    quiz_id: int
    quiz: QuizResponse
    status: str
    total_points: int
    earned_points: int
    score: float
    started_at: datetime
    completed_at: Optional[datetime] = None
    time_spent_seconds: Optional[int] = None
    passed: bool = False
    answers: List["QuizAnswerDetailResponse"] = []

    model_config = {"from_attributes": True}


class QuizAttemptHistoryResponse(BaseModel):
    """Response for quiz attempt history."""

    attempts: List[QuizAttemptResponse]
    total: int
    best_score: Optional[float] = None
    average_score: Optional[float] = None
    total_attempts: int
    passed_attempts: int


# === Quiz Answer Schemas ===


class QuizAnswerCreate(BaseModel):
    """Schema for submitting an answer."""

    answer: str = Field(..., min_length=1, max_length=500)


class QuizAnswerResponse(BaseModel):
    """Response schema for quiz answer."""

    id: int
    attempt_id: int
    question_id: int
    answer_text: str
    is_correct: bool
    points_earned: int
    ai_feedback: Optional[str] = None
    ai_confidence: Optional[float] = None
    answered_at: datetime

    model_config = {"from_attributes": True}


class QuizAnswerDetailResponse(BaseModel):
    """Detailed answer response with question details."""

    id: int
    question_id: int
    question_text: str
    question_type: QuestionType
    answer_text: str
    correct_answer: str
    is_correct: bool
    points_earned: int
    max_points: int
    ai_feedback: Optional[str] = None
    ai_confidence: Optional[float] = None
    explanation: Optional[str] = None
    answered_at: datetime

    model_config = {"from_attributes": True}


# === Quiz Statistics Schemas ===


class QuizStatisticsResponse(BaseModel):
    """Statistics for a quiz."""

    quiz_id: int
    title: str
    total_attempts: int
    average_score: float
    pass_rate: float
    average_time_seconds: float
    difficulty_distribution: Dict[str, int]
    question_statistics: List[Dict[str, Any]]


class UserQuizHistoryResponse(BaseModel):
    """User's quiz history."""

    user_id: int
    total_quizzes_taken: int
    total_questions_answered: int
    average_score: float
    best_score: float
    quizzes_by_difficulty: Dict[str, int]
    recent_attempts: List[QuizAttemptResponse]
    performance_trend: List[Dict[str, Any]]


# === Attempt endpoints ===


class AttemptStartedResponse(BaseModel):
    """An attempt that was just started, or the in-progress one being resumed."""

    id: int
    user_id: int
    quiz_id: int
    status: str
    started_at: datetime
    time_limit_minutes: Optional[int] = None


class AnswerSourceCitation(BaseModel):
    """Where in the learner's material a question came from."""

    chunk_id: Optional[int] = None
    page: Optional[int] = None
    text: Optional[str] = None


class AttemptSummary(BaseModel):
    id: int
    quiz_id: int
    quiz_title: str
    status: str
    score: float
    total_points: int
    earned_points: int
    passed: bool
    started_at: datetime
    completed_at: Optional[datetime] = None
    time_spent_seconds: Optional[int] = None


class AttemptQuestionReview(BaseModel):
    """One answered question with the learner's answer and the correct one."""

    id: int
    question_text: str
    question_type: str
    options: Optional[Dict[str, Optional[str]]] = None
    user_answer: str
    correct_answer: str
    is_correct: bool
    points_earned: int
    max_points: int
    explanation: Optional[str] = None
    ai_feedback: Optional[str] = None
    ai_confidence: Optional[float] = None
    source_citation: Optional[AnswerSourceCitation] = None


class AttemptReviewResponse(BaseModel):
    attempt: AttemptSummary
    questions: List[AttemptQuestionReview]


class AnswerResultResponse(BaseModel):
    """The graded outcome of one submitted answer."""

    question_id: int
    is_correct: bool
    answer: str
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None
    source_citation: Optional[AnswerSourceCitation] = None
    points_earned: int
    ai_feedback: Optional[str] = None
    ai_confidence: Optional[float] = None
    attempt_completed: bool


class BatchAnswerResult(BaseModel):
    """Per-question outcome of a batch: either the grade or why it failed."""

    question_id: int
    is_correct: Optional[bool] = None
    explanation: Optional[str] = None
    error: Optional[str] = None


class BatchAttemptState(BaseModel):
    id: int
    score: float
    passed: bool
    total_points: int
    earned_points: int
    completed_at: Optional[datetime] = None


class BatchAnswerResponse(BaseModel):
    results: List[BatchAnswerResult]
    attempt: BatchAttemptState


# Update forward references
QuizGenerateResponse.model_rebuild()
QuizAttemptDetailResponse.model_rebuild()
