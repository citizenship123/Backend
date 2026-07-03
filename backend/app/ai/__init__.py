"""
AI layer — the single place the application talks to AI providers.

Everything provider-specific (endpoints, auth, payload shapes, streaming,
fallbacks) lives inside this package. The rest of the backend imports only
from `app.ai` and never calls a provider directly:

- chat_completion / stream_chat_completion — text generation
- EmbeddingService — vector embeddings (with hash fallback)
- TranscriptionService — voice message speech-to-text

Provider selection (gemini / openrouter / openai) is driven entirely by
settings; swapping providers requires no changes outside this package.
"""

from .client import (
    AIClientError,
    chat_completion,
    chat_completion_with_usage,
    stream_chat_completion,
)
from .embeddings import EmbeddingService, get_embedding_service
from .transcription import (
    SUPPORTED_AUDIO_TYPES,
    TranscriptionService,
    get_transcription_service,
    normalize_audio_mime_type,
)

__all__ = [
    "AIClientError",
    "chat_completion",
    "chat_completion_with_usage",
    "stream_chat_completion",
    "EmbeddingService",
    "get_embedding_service",
    "TranscriptionService",
    "get_transcription_service",
    "SUPPORTED_AUDIO_TYPES",
    "normalize_audio_mime_type",
]
