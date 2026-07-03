"""
Pydantic schemas for request/response validation.
"""

from .auth import (
    GoogleAuthResponse,
    TokenData,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)
from .conversation import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
)
from .document import (
    DocumentChunkResponse,
    DocumentCreate,
    DocumentListResponse,
    DocumentResponse,
    DocumentStatus,
)
from .learning import (
    KnowledgeGapResponse,
    LearningGoalCreate,
    LearningGoalResponse,
    LearningPlanCreate,
    LearningPlanDayResponse,
    LearningPlanResponse,
)
from .payment import (
    CancelSubscriptionRequest,
    CheckoutSessionRequest,
    CheckoutSessionResponse,
    PaymentConfigResponse,
    PaymentResponse,
    PortalSessionResponse,
    SubscriptionResponse,
    UsageResponse,
)
from .quiz import (  # Generation; Quiz; Questions; Attempts; Answers; Statistics; Adaptive; Enums
    AdaptiveQuizConfig,
    AdaptiveQuizState,
    QuestionType,
    QuizAnswerCreate,
    QuizAnswerDetailResponse,
    QuizAnswerResponse,
    QuizAttemptCreate,
    QuizAttemptDetailResponse,
    QuizAttemptHistoryResponse,
    QuizAttemptResponse,
    QuizCreate,
    QuizDifficulty,
    QuizGenerateRequest,
    QuizGenerateResponse,
    QuizListResponse,
    QuizQuestionCreate,
    QuizQuestionResponse,
    QuizQuestionWithCitationResponse,
    QuizResponse,
    QuizStatisticsResponse,
    QuizUpdate,
    UserQuizHistoryResponse,
)
from .telegram import (
    TelegramUserResponse,
    TelegramWebhookUpdate,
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
    "PaymentConfigResponse",
    "CheckoutSessionRequest",
    "CheckoutSessionResponse",
    "PortalSessionResponse",
    "SubscriptionResponse",
    "PaymentResponse",
    "UsageResponse",
    "CancelSubscriptionRequest",
]
