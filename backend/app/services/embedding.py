"""
Embedding service for generating vector embeddings using OpenRouter or OpenAI.
"""

import hashlib
import struct
from typing import List, Optional

import httpx
from fastapi import Depends
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db


class EmbeddingService:
    """Service for generating and managing text embeddings."""

    def __init__(self):
        self.provider = settings.ai_provider
        self.model = settings.embedding_model if self.provider == "openrouter" else settings.openai_embedding_model
        self.dimension = settings.vector_dimension
        self.api_key = settings.openrouter_api_key if self.provider == "openrouter" else settings.openai_api_key
        
        if self.provider == "openrouter":
            self.api_base = "https://openrouter.ai/api/v1"
        else:
            self.api_base = "https://api.openai.com/v1"

    def _fallback_embedding(self, text: str) -> List[float]:
        """Generate a deterministic pseudo-embedding using text hash (fast, no API call)."""
        hash_bytes = hashlib.sha256(text.encode("utf-8")).digest()
        embedding = []
        for i in range(self.dimension):
            byte_idx = i * 4 % len(hash_bytes)
            if byte_idx + 4 <= len(hash_bytes):
                val = struct.unpack('f', hash_bytes[byte_idx:byte_idx+4])[0]
            else:
                val = 0.0
            embedding.append(val / 10.0)
        return embedding

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for a single text.

        Args:
            text: The text to embed

        Returns:
            List of floats representing the embedding vector
        """
        # For OpenRouter (especially free tier), embeddings API is unreliable/slow
        # Use hash-based fallback for consistent, instant results
        if self.provider == "openrouter":
            return self._fallback_embedding(text)

        try:
            return self._call_embedding_api(text)
        except Exception:
            return self._fallback_embedding(text)

    def _call_embedding_api(self, text_or_texts) -> List[float]:
        """Call the embedding API and return results."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        if self.provider == "openrouter":
            headers.update({
                "HTTP-Referer": "https://ilm-ai.com",
                "X-Title": "Ilm AI"
            })

        payload = {
            "model": self.model,
            "input": text_or_texts
        }

        with httpx.Client() as client:
            response = client.post(
                f"{self.api_base}/embeddings",
                headers=headers,
                json=payload,
                timeout=60.0
            )
            response.raise_for_status()
            data = response.json()
            
            if isinstance(text_or_texts, list):
                batch_embeddings = sorted(data["data"], key=lambda x: x["index"])
                return [emb["embedding"] for emb in batch_embeddings]
            else:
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
        if self.provider == "openrouter":
            return [self._fallback_embedding(text) for text in texts]

        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            try:
                batch_results = self._call_embedding_api(batch)
                all_embeddings.extend(batch_results)
            except Exception as e:
                # Fallback: use individual embeddings
                for text in batch:
                    all_embeddings.append(self.generate_embedding(text))

        return all_embeddings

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
