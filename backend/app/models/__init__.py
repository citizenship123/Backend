"""
Database models package.
Imports all models to ensure they are registered with Base.metadata.
"""

from .user import User, UserRole, UserSubscription
from .document import Document, DocumentChunk, DocumentStatus
from .quiz import (
    Quiz,
    QuizQuestion,
    QuizAttempt,
    QuizAnswer,
    QuizDifficulty,
    QuestionType,
)
from .learning import LearningPlan, LearningPlanDay, LearningGoal, KnowledgeGap
from .conversation import Conversation, Message, MessageRole
from .telegram import TelegramUser, TelegramReminder
from .payment import Subscription, Payment, PaymentStatus

__all__ = [
    # User models
    "User",
    "UserRole",
    "UserSubscription",
    # Document models
    "Document",
    "DocumentChunk",
    "DocumentStatus",
    # Quiz models
    "Quiz",
    "QuizQuestion",
    "QuizAttempt",
    "QuizAnswer",
    "QuizDifficulty",
    "QuestionType",
    # Learning models
    "LearningPlan",
    "LearningPlanDay",
    "LearningGoal",
    "KnowledgeGap",
    # Conversation models
    "Conversation",
    "Message",
    "MessageRole",
    # Telegram models
    "TelegramUser",
    "TelegramReminder",
    # Payment models
    "Subscription",
    "Payment",
    "PaymentStatus",
]