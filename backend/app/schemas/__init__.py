"""
Pydantic schemas for request/response validation.
"""

from .auth import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenData,
    TokenResponse,
    GoogleAuthResponse,
)
from .document import (
    DocumentCreate,
    DocumentResponse,
    DocumentChunkResponse,
    DocumentStatus,
    DocumentListResponse,
)
from .quiz import (
    # Generation
    QuizGenerateRequest,
    QuizGenerateResponse,
    # Quiz
    QuizCreate,
    QuizUpdate,
    QuizResponse,
    QuizListResponse,
    # Questions
    QuizQuestionCreate,
    QuizQuestionResponse,
    QuizQuestionWithCitationResponse,
    # Attempts
    QuizAttemptCreate,
    QuizAttemptResponse,
    QuizAttemptDetailResponse,
    QuizAttemptHistoryResponse,
    # Answers
    QuizAnswerCreate,
    QuizAnswerResponse,
    QuizAnswerDetailResponse,
    # Statistics
    QuizStatisticsResponse,
    UserQuizHistoryResponse,
    # Adaptive
    AdaptiveQuizConfig,
    AdaptiveQuizState,
    # Enums
    QuizDifficulty,
    QuestionType,
)
from .learning import (
    LearningGoalCreate,
    LearningGoalResponse,
    LearningPlanCreate,
    LearningPlanResponse,
    LearningPlanDayResponse,
    KnowledgeGapResponse,
)
from .conversation import (
    ConversationCreate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    ChatRequest,
    ChatResponse,
)
from .telegram import (
    TelegramUserResponse,
    TelegramWebhookUpdate,
)
from .payment import (
    SubscriptionResponse,
    PaymentResponse,
    CheckoutSessionCreate,
)

__all__ = [
    # Auth
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "TokenData",
    "TokenResponse",
    "GoogleAuthResponse",
    # Document
    "DocumentCreate",
    "DocumentResponse",
    "DocumentChunkResponse",
    "DocumentStatus",
    "DocumentListResponse",
    # Quiz
    "QuizGenerateRequest",
    "QuizGenerateResponse",
    "QuizCreate",
    "QuizUpdate",
    "QuizResponse",
    "QuizListResponse",
    "QuizQuestionCreate",
    "QuizQuestionResponse",
    "QuizQuestionWithCitationResponse",
    "QuizAttemptCreate",
    "QuizAttemptResponse",
    "QuizAttemptDetailResponse",
    "QuizAttemptHistoryResponse",
    "QuizAnswerCreate",
    "QuizAnswerResponse",
    "QuizAnswerDetailResponse",
    "QuizStatisticsResponse",
    "UserQuizHistoryResponse",
    "AdaptiveQuizConfig",
    "AdaptiveQuizState",
    "QuizDifficulty",
    "QuestionType",
    # Learning
    "LearningGoalCreate",
    "LearningGoalResponse",
    "LearningPlanCreate",
    "LearningPlanResponse",
    "LearningPlanDayResponse",
    "KnowledgeGapResponse",
    # Conversation
    "ConversationCreate",
    "ConversationResponse",
    "MessageCreate",
    "MessageResponse",
    "ChatRequest",
    "ChatResponse",
    # Telegram
    "TelegramUserResponse",
    "TelegramWebhookUpdate",
    # Payment
    "SubscriptionResponse",
    "PaymentResponse",
    "CheckoutSessionCreate",
]