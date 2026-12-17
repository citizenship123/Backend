"""
Database models package.
Imports all models to ensure they are registered with Base.metadata.
"""

from .conversation import Conversation, Message, MessageRole
from .document import Document, DocumentChunk, DocumentStatus
from .learning import KnowledgeGap, LearningGoal, LearningPlan, LearningPlanDay
from .quiz import (
    QuestionType,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizDifficulty,
    QuizQuestion,
)
from .telegram import TelegramReminder, TelegramStreak, TelegramUser
from .user import RefreshSession, User, UserRole
from .workspace import (
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
    WorkspaceVisibility,
)

__all__ = [
    # User models
    "User",
    "UserRole",
    "RefreshSession",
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
    # Workspace models
    "Workspace",
    "WorkspaceMember",
    "WorkspaceRole",
    "WorkspaceVisibility",
]
