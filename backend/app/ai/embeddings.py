"""
Embedding service for generating vector embeddings using Gemini or OpenAI.
"""

import hashlib
import logging
import math
import time
from typing import List, Optional

import httpx
from fastapi import Depends
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db

logger = logging.getLogger(__name__)

# Circuit breaker: once the embedding API rejects our credentials, stop
# calling it for the lifetime of the process instead of failing once per
# chunk (a 100-chunk document would otherwise make 100+ doomed HTTP calls).
_api_auth_failed = False


class EmbeddingService:
    """Service for generating and managing text embeddings."""

    def __init__(self):
        self.provider = settings.ai_provider
        self.model = settings.ai_embedding_model
        self.dimension = settings.vector_dimension
        self.api_key = settings.ai_api_key
        self.api_base = settings.ai_api_base

    def _api_usable(self) -> bool:
        """Whether the embedding API is worth calling at all."""
        return bool(self.api_key) and not _api_auth_failed

    @staticmethod
    def _record_api_failure(error: Exception) -> None:
        """Disable further API calls when credentials are rejected."""
        global _api_auth_failed
        if (
            isinstance(error, httpx.HTTPStatusError)
            and error.response.status_code in (401, 403)
            and not _api_auth_failed
        ):
            _api_auth_failed = True
            logger.warning(
                "Embedding API rejected the request (%s) — check your API key. "
                "Disabling semantic embeddings until restart.",
                error.response.status_code,
            )

    def embed_query_or_none(self, text: str) -> Optional[List[float]]:
        """Return a real vector or None; hash vectors must not rank real vectors."""
        if not self._api_usable():
            return None
        try:
            return self._call_embedding_api(text)
        except Exception as error:
            self._record_api_failure(error)
            logger.warning("Query embedding unavailable: %s", type(error).__name__)
            return None

    def _fallback_embedding(self, text: str) -> List[float]:
        """
        Deterministic, bounded, unit-normalised pseudo-embedding (no API call).

        This is semantically weak — it only captures exact-text similarity, not
        meaning — so it must NEVER be stored in the vector index as if it were a
        real embedding (that silently poisons semantic search). Callers that
        persist embeddings should use ``embed_texts_or_none`` instead. This exists
        only so a missing API degrades to something numerically safe rather than
        crashing. Earlier versions unpacked raw hash bytes as float32, producing
        values up to ~1e38 that overflowed downstream cosine math.
        """
        hash_bytes = hashlib.sha256(text.encode("utf-8")).digest()
        vec = [
            ((hash_bytes[(i * 7) % len(hash_bytes)]) / 127.5) - 1.0 for i in range(self.dimension)
        ]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for a single text.

        Args:
            text: The text to embed

        Returns:
            List of floats representing the embedding vector
        """
        if not self._api_usable():
            return self._fallback_embedding(text)

        try:
            return self._call_embedding_api(text)
        except Exception as e:
            self._record_api_failure(e)
            return self._fallback_embedding(text)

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

    def generate_embeddings_batch(
        self, texts: List[str], batch_size: int = 32
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts to process per batch

        Returns:
            List of embedding vectors
        """
        if not self._api_usable():
            return [self._fallback_embedding(text) for text in texts]

        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            if not self._api_usable():
                all_embeddings.extend(self._fallback_embedding(text) for text in batch)
                continue
            try:
                batch_results = self._call_embedding_api(batch)
                all_embeddings.extend(batch_results)
            except Exception as e:
                # Do NOT retry per-text via the API — if the batch failed, per-text
                # calls will almost certainly fail too and multiply the latency.
                self._record_api_failure(e)
                all_embeddings.extend(self._fallback_embedding(text) for text in batch)

        return all_embeddings

    def embed_texts_or_none(
        self, texts: List[str], batch_size: int = 32
    ) -> List[Optional[List[float]]]:
        """
        Embed texts for persistence in the vector index, returning ``None`` for
        any text that could only be produced by the hash fallback.

        Storing a real embedding for some chunks and a hash pseudo-embedding for
        others makes them incomparable and silently corrupts retrieval, so when
        the API is unavailable we persist ``None`` (the chunk stays searchable via
        keyword fallback and can be re-embedded later) instead of fake vectors.
        """
        if not self._api_usable():
            return [None] * len(texts)

        results: List[Optional[List[float]]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            if not self._api_usable():
                results.extend([None] * len(batch))
                continue
            try:
                results.extend(self._call_embedding_api(batch))
            except Exception as e:
                self._record_api_failure(e)
                results.extend([None] * len(batch))
        return results

    def compute_text_hash(self, text: str) -> str:
        """
        Compute a hash of the text for deduplication.

        Args:
            text: The text to hash

        Returns:
            SHA-256 hash of the text
        """
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def truncate_text(self, text: str, max_tokens: int = 8000) -> str:
        """
        Truncate text to fit within token limit.

        Args:
            text: The text to truncate
            max_tokens: Maximum number of tokens

        Returns:
            Truncated text
        """
        # Rough estimation: 1 token ≈ 4 characters for English
        max_chars = max_tokens * 4
        if len(text) <= max_chars:
            return text
        return text[:max_chars]

    def get_embedding_dimension(self) -> int:
        """Get the dimension of embedding vectors."""
        return self.dimension


def get_embedding_service() -> EmbeddingService:
    """Dependency for getting EmbeddingService."""
    return EmbeddingService()
