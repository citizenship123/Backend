"""
Embedding service for generating vector embeddings using Gemini or OpenAI.
"""

import logging
import time
from typing import List, Optional

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

# Circuit breaker: once the embedding API rejects our credentials, stop
# calling it instead of failing once per chunk (a 100-chunk document would
# otherwise make 100+ doomed HTTP calls). The breaker closes again after a
# pause, so a corrected or re-enabled key is picked up without a restart.
AUTH_FAILURE_PAUSE_SECONDS = 300.0
_auth_rejected_until = 0.0  # time.monotonic() value; 0 means "not paused"


class EmbeddingService:
    """Service for generating and managing text embeddings."""

    def __init__(self):
        self.provider = settings.ai_provider
        self.model = settings.ai_embedding_model
        self.dimension = settings.vector_dimension
        self.api_key = settings.ai_api_key
        self.api_base = settings.ai_api_base

    def is_available(self) -> bool:
        """Whether the embedding API is worth calling at all."""
        return bool(self.api_key) and time.monotonic() >= _auth_rejected_until

    @staticmethod
    def _record_api_failure(error: Exception) -> None:
        """Pause API calls for a while when credentials are rejected."""
        global _auth_rejected_until
        if isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (401, 403):
            _auth_rejected_until = time.monotonic() + AUTH_FAILURE_PAUSE_SECONDS
            logger.warning(
                "Embedding API rejected the request (%s) — check your API key. "
                "Pausing semantic embeddings for %d seconds.",
                error.response.status_code,
                AUTH_FAILURE_PAUSE_SECONDS,
            )

    def embed_query_or_none(self, text: str) -> Optional[List[float]]:
        """Return a real vector, or None when the API is unavailable."""
        if not self.is_available():
            return None
        try:
            return self._call_embedding_api(text)
        except Exception as error:
            self._record_api_failure(error)
            logger.warning("Query embedding unavailable: %s", type(error).__name__)
            return None

    def _call_embedding_api(self, text_or_texts) -> List[float]:
        """Call the embedding API and return results."""
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        # Request vectors matching the configured pgvector dimension
        # (gemini-embedding-001 defaults to 3072, text-embedding-3-* to 1536).
        payload = {"model": self.model, "input": text_or_texts, "dimensions": self.dimension}

        # Retry transient rate limits (429) with backoff so chunks aren't dropped
        # (a dropped batch is stored un-embedded and becomes unsearchable).
        response = None
        for attempt in range(3):
            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/embeddings", headers=headers, json=payload, timeout=30.0
                )
            if response.status_code == 429 and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            break

        response.raise_for_status()
        data = response.json()

        if isinstance(text_or_texts, list):
            items = data["data"]
            # OpenAI returns an "index" on each item; Gemini's OpenAI-compat layer
            # does not. Sort by index only when present — otherwise rely on the
            # documented guarantee that results come back in input order. (Assuming
            # "index" unconditionally silently broke every batch call, tripping the
            # hash fallback and corrupting the vector store.)
            if all("index" in item for item in items):
                items = sorted(items, key=lambda x: x["index"])
            return [item["embedding"] for item in items]
        return data["data"][0]["embedding"]

    def embed_texts_or_none(
        self, texts: List[str], batch_size: int = 32
    ) -> List[Optional[List[float]]]:
        """
        Embed texts for persistence in the vector index, returning ``None`` for
        any text the API could not embed.

        A stand-in vector would be incomparable with real ones and silently
        corrupt retrieval, so when the API is unavailable we persist ``None``:
        the chunk stays searchable via keyword fallback and can be re-embedded
        later (scripts/reembed_chunks.py).
        """
        if not self.is_available():
            return [None] * len(texts)

        results: List[Optional[List[float]]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            if not self.is_available():
                results.extend([None] * len(batch))
                continue
            try:
                results.extend(self._call_embedding_api(batch))
            except Exception as e:
                self._record_api_failure(e)
                results.extend([None] * len(batch))
        return results


def get_embedding_service() -> EmbeddingService:
    """Dependency for getting EmbeddingService."""
    return EmbeddingService()
