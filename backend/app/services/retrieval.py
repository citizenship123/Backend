"""
Advanced retrieval service with multi-stage filtering and optimization.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends
from sqlalchemy import and_, func, text
from sqlalchemy.orm import Session

from ..ai import EmbeddingService, get_embedding_service
from ..config import settings
from ..database import get_db
from ..models.document import Document, DocumentChunk, DocumentStatus
from .access import readable_documents


@dataclass
class RetrievalResult:
    """Result of a retrieval operation."""

    chunk_id: int
    document_id: int
    content: str
    score: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    language: str = "en"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "content": self.content,
            "score": self.score,
            "metadata": self.metadata,
            "page_number": self.page_number,
            "section_title": self.section_title,
            "language": self.language,
        }


@dataclass
class RetrievalMetrics:
    """Metrics for retrieval operation."""

    total_candidates: int = 0
    after_metadata_filter: int = 0
    after_reranking: int = 0
    final_results: int = 0
    retrieval_time_ms: float = 0.0
    embedding_time_ms: float = 0.0
    reranking_time_ms: float = 0.0


class RetrievalService:
    """Multi-stage retrieval service for optimal RAG performance."""

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service

        # Retrieval parameters
        self.initial_k = 20  # Initial candidates from vector search
        self.final_k = 5  # Final results after reranking
        self.similarity_threshold = 0.3
        self.language_boost = 0.1  # Boost for matching language
        self.enable_reranking = True  # MMR diversity re-rank of candidates

    def retrieve(
        self,
        query: str,
        user_id: int,
        k: Optional[int] = None,
        document_ids: Optional[List[int]] = None,
        languages: Optional[List[str]] = None,
        date_range: Optional[Tuple[str, str]] = None,
        min_similarity: Optional[float] = None,
    ) -> Tuple[List[RetrievalResult], RetrievalMetrics]:
        """
        Multi-stage retrieval with filtering and optimization.

        Args:
            query: Search query
            user_id: User ID for access control
            k: Number of results to return
            document_ids: Optional document ID filter
            languages: Optional language filter
            date_range: Optional date range filter (start, end)
            min_similarity: Minimum similarity threshold

        Returns:
            Tuple of (results, metrics)
        """
        start_time = time.time()
        metrics = RetrievalMetrics()

        # Stage 1: Generate query embedding
        embed_start = time.time()
        query_embedding = self.embedding_service.generate_embedding(query)
        metrics.embedding_time_ms = (time.time() - embed_start) * 1000

        # Stage 2: Vector search
        candidates = self._vector_search(
            query_embedding=query_embedding,
            user_id=user_id,
            k=self.initial_k,
            document_ids=document_ids,
            min_similarity=min_similarity or self.similarity_threshold,
        )
        metrics.total_candidates = len(candidates)

        # Stage 3: Metadata filtering
        if languages or date_range:
            candidates = self._filter_by_metadata(
                candidates=candidates,
                languages=languages,
                date_range=date_range,
            )
        metrics.after_metadata_filter = len(candidates)

        # Stage 4: Re-ranking (MMR diversity re-rank)
        if candidates and self.enable_reranking:
            candidates = self._rerank(
                query=query,
                candidates=candidates,
                k=k or self.final_k,
            )
            metrics.reranking_time_ms = (time.time() - start_time) * 1000

        metrics.final_results = len(candidates)
        metrics.retrieval_time_ms = (time.time() - start_time) * 1000

        return candidates, metrics

    def _vector_search(
        self,
        query_embedding: List[float],
        user_id: int,
        k: int,
        document_ids: Optional[List[int]] = None,
        min_similarity: float = 0.3,
    ) -> List[RetrievalResult]:
        """Perform vector similarity search using pgvector."""

        # Convert embedding to string format for pgvector
        embedding_str = "[" + ",".join(map(str, query_embedding)) + "]"

        # Build base query
        query = (
            self.db.query(
                DocumentChunk,
                (1 - DocumentChunk.embedding.cosine_distance(query_embedding)).label("similarity"),
                Document.title.label("document_title"),
                Document.language.label("document_language"),
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .filter(
                and_(
                    readable_documents(user_id),
                    Document.status == DocumentStatus.COMPLETED,
                    DocumentChunk.embedding.isnot(None),
                )
            )
        )

        # Add document filter if specified
        if document_ids:
            query = query.filter(DocumentChunk.document_id.in_(document_ids))

        # Order by similarity and limit
        query = query.order_by(DocumentChunk.embedding.cosine_distance(query_embedding)).limit(
            k * 2
        )  # Get more for filtering

        results = query.all()

        # Filter by similarity threshold and convert to RetrievalResult
        retrieval_results = []
        for chunk, similarity, doc_title, doc_language in results:
            if similarity >= min_similarity:
                metadata = {}
                if doc_title:
                    metadata["document_title"] = doc_title

                result = RetrievalResult(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    content=chunk.content,
                    score=round(float(similarity), 4),
                    metadata=metadata,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    language=doc_language or "en",
                )
                retrieval_results.append(result)

        return retrieval_results

    def _filter_by_metadata(
        self,
        candidates: List[RetrievalResult],
        languages: Optional[List[str]] = None,
        date_range: Optional[Tuple[str, str]] = None,
    ) -> List[RetrievalResult]:
        """Filter candidates by metadata."""
        filtered = []

        for candidate in candidates:
            # Language filter with boost
            if languages:
                if candidate.language in languages:
                    candidate.score += self.language_boost
                    filtered.append(candidate)
                # Keep non-matching language results but with lower priority
                elif candidate.score > 0.5:  # Still include if high similarity
                    filtered.append(candidate)
            else:
                filtered.append(candidate)

        # Sort by score after filtering
        filtered.sort(key=lambda x: x.score, reverse=True)

        return filtered

    def _rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        k: int,
    ) -> List[RetrievalResult]:
        """
        Re-rank candidates using cross-encoder or semantic similarity.

        For production, you would use a cross-encoder model like:
        - cross-encoder/ms-marco-MiniLM-L-6-v2
        - cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (multilingual)
        """
        # Placeholder for cross-encoder reranking
        # In production, implement actual cross-encoder scoring

        # For now, use Maximal Marginal Relevance (MMR) for diversity
        return self._mmr_rerank(query, candidates, k)

    def _mmr_rerank(
        self,
        query: str,
        candidates: List[RetrievalResult],
        k: int,
        lambda_param: float = 0.5,
    ) -> List[RetrievalResult]:
        """
        Maximal Marginal Relevance reranking for diversity.

        Balances relevance to query with diversity from already selected results.
        """
        if not candidates:
            return []

        # Generate embeddings for candidates (cache these in production)
        candidate_embeddings = []
        for candidate in candidates:
            emb = self.embedding_service.generate_embedding(candidate.content)
            candidate_embeddings.append(emb)

        # Query embedding
        query_embedding = self.embedding_service.generate_embedding(query)

        # MMR algorithm
        selected = []
        remaining = list(range(len(candidates)))

        # Select first result (most similar to query)
        if remaining:
            best_idx = remaining[0]  # Already sorted by similarity
            selected.append(best_idx)
            remaining.remove(best_idx)

        # Select remaining results
        while len(selected) < k and remaining:
            best_score = -float("inf")
            best_idx = None

            for idx in remaining:
                # Relevance to query
                query_sim = self._cosine_similarity(query_embedding, candidate_embeddings[idx])

                # Diversity from selected results
                max_selected_sim = 0
                for sel_idx in selected:
                    sim = self._cosine_similarity(
                        candidate_embeddings[idx],
                        candidate_embeddings[sel_idx],
                    )
                    max_selected_sim = max(max_selected_sim, sim)

                # MMR score
                mmr_score = lambda_param * query_sim - (1 - lambda_param) * max_selected_sim

                if mmr_score > best_score:
                    best_score = mmr_score
                    best_idx = idx

            if best_idx is not None:
                selected.append(best_idx)
                remaining.remove(best_idx)

        # Return results in selected order
        return [candidates[i] for i in selected]

    def _cosine_similarity(
        self,
        emb1: List[float],
        emb2: List[float],
    ) -> float:
        """Calculate cosine similarity between two embeddings."""
        dot_product = sum(a * b for a, b in zip(emb1, emb2))
        magnitude1 = sum(a * a for a in emb1) ** 0.5
        magnitude2 = sum(b * b for b in emb2) ** 0.5

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def retrieve_with_cache(
        self,
        query: str,
        user_id: int,
        cache_service: Any,  # Redis cache service
        **kwargs,
    ) -> Tuple[List[RetrievalResult], RetrievalMetrics]:
        """Retrieve with caching support."""
        # Generate cache key
        cache_key = f"retrieval:{hash(query)}:{user_id}:{hash(str(kwargs))}"

        # Try cache first
        cached = cache_service.get(cache_key)
        if cached:
            results = [RetrievalResult(**r) for r in json.loads(cached)]
            metrics = RetrievalMetrics()  # Empty metrics for cache hit
            return results, metrics

        # Perform retrieval
        results, metrics = self.retrieve(query, user_id, **kwargs)

        # Cache results (1 hour TTL)
        cache_service.setex(
            cache_key,
            3600,
            json.dumps([r.to_dict() for r in results]),
        )

        return results, metrics


def get_retrieval_service(
    db=Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> RetrievalService:
    """Get retrieval service instance."""
    return RetrievalService(db, embedding_service)
