"""
API routes package.
Exports all routers for inclusion in the main FastAPI app.
"""

from .auth import router as auth_router
from .chat import router as chat_router
from .documents import router as document_router
from .learning import router as learning_router
from .profile import router as profile_router
from .quiz import router as quiz_router
from .telegram import router as telegram_router
from .workspaces import router as workspaces_router

__all__ = [
    "auth_router",
    "chat_router",
    "document_router",
    "learning_router",
    "profile_router",
    "quiz_router",
    "telegram_router",
    "workspaces_router",
]
