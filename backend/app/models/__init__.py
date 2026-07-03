"""
Database models package.
Imports all models to ensure they are registered with Base.metadata.
"""

from .conversation import Conversation, Message, MessageRole
from .document import Document, DocumentChunk, DocumentStatus
from .learning import KnowledgeGap, LearningGoal, LearningPlan, LearningPlanDay
from .payment import Payment, PaymentStatus, Subscription
from .quiz import (
    QuestionType,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
)
from .telegram import TelegramReminder, TelegramStreak, TelegramUser
from .user import User, UserRole

__all__ = [
    # User models
    "User",
    "UserRole",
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
    "TelegramStreak",
    # Payment models
    "Subscription",
    "Payment",
    "PaymentStatus",
]
