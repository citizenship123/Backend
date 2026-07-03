"""
RAG (Retrieval-Augmented Generation) service for document-based Q&A.
"""

import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import Depends, HTTPException
from sqlalchemy import and_
from sqlalchemy.orm import Session, joinedload

from ..ai import (
    EmbeddingService,
    chat_completion_with_usage,
    get_embedding_service,
    stream_chat_completion,
)
from ..config import settings
from ..database import get_db
from ..models.conversation import Conversation, Message
from ..models.document import Document, DocumentChunk, DocumentStatus
from ..models.user import User

logger = logging.getLogger(__name__)


class RAGService:
    """Service for RAG-based document Q&A."""

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service
        # Response metadata + "is AI configured" checks; all provider I/O
        # goes through app.ai.
        self.model = settings.ai_chat_model
        self.api_key = settings.ai_api_key

    def retrieve_relevant_chunks(
        self,
        query: str,
        user_id: int,
        k: int = 5,
        document_ids: Optional[List[int]] = None,
        min_score: float = 0.35,
    ) -> List[Dict]:
        """
        Retrieve the most relevant document chunks for a query using semantic
        similarity between the query embedding and each chunk's stored
        embedding (cosine similarity computed in-process over the JSON-stored
        vectors — no pgvector extension required).

        Falls back to keyword search only when semantic search is impossible:
        when nothing has been embedded yet, or when the embedding API is down
        (so the query would be a hash fallback that is not comparable to the
        real chunk embeddings).

        Args:
            query: The user's question
            user_id: User ID for filtering documents
            k: Number of chunks to retrieve
            document_ids: Optional list of specific document IDs to search
            min_score: Minimum cosine similarity to keep a chunk

        Returns:
            List of chunks with metadata and scores, best match first
        """
        query = (query or "").strip()
        if not query:
            return []

        # If the embedding API is unavailable, the query would be embedded with
        # the deterministic hash fallback, which is not comparable to the real
        # chunk embeddings — keyword search is the better degradation here.
        if not self.embedding_service._api_usable():
            return self._text_retrieval(query, user_id, k, document_ids)

        chunk_query = (
            self.db.query(DocumentChunk)
            .join(Document, DocumentChunk.document_id == Document.id)
            .options(joinedload(DocumentChunk.document))
            .filter(
                and_(
                    Document.user_id == user_id,
                    Document.status == DocumentStatus.COMPLETED,
                    DocumentChunk.embedding.isnot(None),
                )
            )
        )
        if document_ids:
            chunk_query = chunk_query.filter(DocumentChunk.document_id.in_(document_ids))

        chunks = chunk_query.all()
        if not chunks:
            # Nothing embedded yet — degrade gracefully to keyword search.
            return self._text_retrieval(query, user_id, k, document_ids)

        query_embedding = self.embedding_service.generate_embedding(query)
        scored = self._rank_by_similarity(query_embedding, chunks)
        if not scored:
            return self._text_retrieval(query, user_id, k, document_ids)

        results = [
            self._format_chunk(chunk, score) for score, chunk in scored if score >= min_score
        ]
        # Always give the model *something* to work with when we have material:
        # if every chunk fell below the threshold, keep the top matches anyway.
        if not results:
            results = [self._format_chunk(chunk, score) for score, chunk in scored[:k]]
        return results[:k]

    def _rank_by_similarity(self, query_embedding: List[float], chunks: List[Any]) -> List[tuple]:
        """
        Rank chunks by cosine similarity to the query embedding.

        Returns a list of (score, chunk) tuples sorted by score descending,
        using a single vectorised numpy matrix multiply. Chunks whose stored
        embedding is missing or of a mismatched dimension are skipped.
        """
        import numpy as np

        # float64 throughout: legacy chunks may hold out-of-range values from an
        # old hash fallback; float64 avoids overflow so we can filter them safely.
        q = np.asarray(query_embedding, dtype=np.float64)
        q_norm = np.linalg.norm(q)
        if not np.isfinite(q_norm) or q_norm == 0:
            return []
        q = q / q_norm
        dim = int(q.shape[0])

        valid = [c for c in chunks if c.embedding and len(c.embedding) == dim]
        if not valid:
            return []

        matrix = np.asarray([c.embedding for c in valid], dtype=np.float64)
        norms = np.linalg.norm(matrix, axis=1)
        sims = np.full(len(valid), -1.0)
        ok = np.isfinite(norms) & (norms > 0)
        sims[ok] = (matrix[ok] @ q) / norms[ok]
        sims = np.nan_to_num(sims, nan=-1.0, posinf=-1.0, neginf=-1.0)

        order = np.argsort(-sims)
        return [(float(sims[i]), valid[i]) for i in order]

    def _text_retrieval(
        self,
        query: str,
        user_id: int,
        k: int,
        document_ids: Optional[List[int]],
    ) -> List[Dict]:
        """Simple text-based retrieval when pgvector is unavailable."""
        # Get the user's completed documents
        doc_query = self.db.query(Document).filter(
            and_(
                Document.user_id == user_id,
                Document.status == DocumentStatus.COMPLETED,
            )
        )
        if document_ids:
            doc_query = doc_query.filter(Document.id.in_(document_ids))

        documents = doc_query.all()
        if not documents:
            return []

        doc_ids = [d.id for d in documents]
        chunks = (
            self.db.query(DocumentChunk)
            .filter(DocumentChunk.document_id.in_(doc_ids))
            .limit(k * 3)
            .all()
        )

        # Score chunks by keyword overlap with the query
        query_words = set(query.lower().split())
        scored_chunks = []
        for chunk in chunks:
            chunk_words = set(chunk.content.lower().split())
            overlap = len(query_words & chunk_words)
            score = overlap / max(len(query_words), 1)
            if score > 0:
                scored_chunks.append(self._format_chunk(chunk, score))

        scored_chunks.sort(key=lambda x: x["score"], reverse=True)
        if scored_chunks:
            return scored_chunks[:k]

        # When keyword overlap fails, still provide the first chunks from the
        # user's selected corpus so chat can answer from uploaded material.
        return [self._format_chunk(chunk, 0.1) for chunk in chunks[:k]]

    def _format_chunk(self, chunk: Any, score: float) -> Dict:
        """Format a DocumentChunk into a result dict."""
        return {
            "id": chunk.id,
            "content": chunk.content,
            "document_id": chunk.document_id,
            "document_title": chunk.document.title if chunk.document else None,
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
            "section_title": chunk.section_title,
            "score": round(score, 4),
        }

    def generate_answer(
        self,
        query: str,
        retrieved_chunks: List[Dict],
        conversation_history: Optional[List[Dict]] = None,
        language: str = "en",
        user_context: str = "",
    ) -> Dict:
        """
        Generate an answer based on retrieved chunks.

        Args:
            query: The user's question
            retrieved_chunks: List of relevant document chunks
            conversation_history: Optional conversation history
            language: Response language (en, uz, ru)

        Returns:
            Dict with answer, sources, and metadata
        """
        if not retrieved_chunks:
            return {
                "answer": (
                    "I could not find processed source material for this question yet. "
                    "Upload a document or wait until processing finishes, then ask again."
                ),
                "sources": [],
                "citations": [],
                "confidence": "low",
                "model": "local-rag-fallback",
                "tokens_used": 0,
            }

        if not self.api_key:
            return self._generate_local_answer(query, retrieved_chunks)

        messages = self._build_messages(
            query, retrieved_chunks, conversation_history, language, user_context
        )

        # Call AI API
        try:
            answer, tokens_used = chat_completion_with_usage(
                messages,
                temperature=0.3,
                max_tokens=settings.openai_max_tokens,
                timeout=45.0,
            )

            # Extract citations
            citations = self._extract_citations(answer, retrieved_chunks)

            # Calculate confidence based on retrieval quality
            confidence = self._calculate_confidence(retrieved_chunks)

            return {
                "answer": answer,
                "sources": retrieved_chunks,
                "citations": citations,
                "confidence": confidence,
                "model": self.model,
                "tokens_used": tokens_used,
            }

        except Exception:
            logger.exception("LLM generation failed; using local source-grounded fallback")
            return self._generate_local_answer(query, retrieved_chunks)

    def _build_learner_context(self, user_id: int) -> str:
        """
        Build a short learner-profile summary so the companion can personalise
        its help (weak areas, quiz performance, active plan). Returns "" when
        there's nothing useful yet, and never raises.
        """
        try:
            from ..models.learning import KnowledgeGap, LearningPlan
            from ..models.quiz import QuizAttempt

            lines: List[str] = []

            user = self.db.query(User).filter(User.id == user_id).first()
            if user and user.full_name:
                lines.append(f"- Name: {user.full_name}")

            completed = (
                self.db.query(QuizAttempt)
                .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed_at.isnot(None))
                .all()
            )
            if completed:
                avg = sum(a.score for a in completed) / len(completed)
                lines.append(f"- Quiz average: {round(avg)}% across {len(completed)} completed quiz(zes)")

            gaps = (
                self.db.query(KnowledgeGap)
                .filter(KnowledgeGap.user_id == user_id, KnowledgeGap.is_resolved.is_(False))
                .all()
            )
            if gaps:
                topics = ", ".join(g.topic for g in gaps[:5])
                lines.append(f"- Weak areas to reinforce: {topics}")

            plan = (
                self.db.query(LearningPlan)
                .filter(LearningPlan.user_id == user_id, LearningPlan.is_active.is_(True))
                .order_by(LearningPlan.id.desc())
                .first()
            )
            if plan:
                lines.append(
                    f'- Active study plan: "{plan.title}" — day {plan.current_day} of '
                    f"{plan.total_days} ({round(plan.completion_percentage)}% complete)"
                )

            if not lines:
                return ""

            return (
                "Learner profile (use this to tailor your help — proactively connect answers to "
                "their weak areas and plan when relevant; do not recite this list verbatim):\n"
                + "\n".join(lines)
            )
        except Exception:
            logger.exception("Failed to build learner context for user=%s", user_id)
            return ""

    def _build_messages(
        self,
        query: str,
        retrieved_chunks: List[Dict],
        conversation_history: Optional[List[Dict]],
        language: str,
        user_context: str = "",
    ) -> List[Dict]:
        """Build the chat messages (system + history + user with context)."""
        context_parts = []
        for i, chunk in enumerate(retrieved_chunks, 1):
            source_info = ""
            if chunk.get("document_title"):
                source_info = f" (Source: {chunk['document_title']}"
                if chunk.get("page_number"):
                    source_info += f", p. {chunk['page_number']}"
                source_info += ")"
            context_parts.append(f"[{i}]{source_info}\n{chunk['content']}")

        context = "\n\n".join(context_parts)
        n = len(retrieved_chunks)
        source_word = "source" if n == 1 else "sources"

        user_prompt = f"""Context information from documents ({n} numbered {source_word}, [1] to [{n}]):
{context}

Question: {query}

Answer using ONLY the context above. When you reference a source, cite it as [n] \
where 1 <= n <= {n}; never cite a number outside that range. If the context does \
not contain the answer, say so clearly instead of guessing."""

        system_content = self._build_system_prompt(language)
        if user_context:
            system_content += "\n\n" + user_context

        messages = [
            {"role": "system", "content": system_content},
        ]
        if conversation_history:
            messages.extend(conversation_history[-6:])  # Last 6 messages
        messages.append({"role": "user", "content": user_prompt})
        return messages

    async def generate_answer_stream(
        self,
        query: str,
        retrieved_chunks: List[Dict],
        conversation_history: Optional[List[Dict]] = None,
        language: str = "en",
        user_context: str = "",
    ) -> AsyncGenerator[Dict, None]:
        """
        Stream an answer token-by-token.

        Yields dicts:
        - {"type": "delta", "text": "..."} for each token
        - {"type": "done", "answer": ..., "sources": ..., "citations": ...,
           "confidence": ..., "model": ..., "tokens_used": ...} at the end
        """
        # No chunks or no API key — fall back to the non-streaming path,
        # emitting the whole answer as a single delta.
        if not retrieved_chunks or not self.api_key:
            response = self.generate_answer(
                query, retrieved_chunks, conversation_history, language, user_context
            )
            yield {"type": "delta", "text": response["answer"]}
            yield {"type": "done", **response}
            return

        messages = self._build_messages(
            query, retrieved_chunks, conversation_history, language, user_context
        )

        answer = ""
        tokens_used = 0
        try:
            async for event in stream_chat_completion(
                messages,
                temperature=0.3,
                max_tokens=settings.openai_max_tokens,
                timeout=60.0,
            ):
                if event["type"] == "delta":
                    answer += event["text"]
                    yield event
                elif event["type"] == "usage":
                    tokens_used = event["total_tokens"]
        except Exception:
            # Stream failed before any token arrived — use the local fallback.
            logger.exception("LLM stream failed after %d chars; falling back", len(answer))
            if not answer:
                response = self._generate_local_answer(query, retrieved_chunks)
                answer = response["answer"]
                yield {"type": "delta", "text": answer}
                yield {"type": "done", **response}
                return

        yield {
            "type": "done",
            "answer": answer,
            "sources": retrieved_chunks,
            "citations": self._extract_citations(answer, retrieved_chunks),
            "confidence": self._calculate_confidence(retrieved_chunks),
            "model": self.model,
            "tokens_used": tokens_used,
        }

    async def chat_stream(
        self,
        user_id: int,
        query: str,
        conversation_id: Optional[int] = None,
        document_ids: Optional[List[int]] = None,
        language: str = "en",
    ) -> AsyncGenerator[Dict, None]:
        """
        Streaming version of chat(): retrieval + token-by-token generation.

        Yields the same events as generate_answer_stream; the final "done"
        event additionally carries "knowledge_gap" when detected.
        """
        try:
            retrieved_chunks = self.retrieve_relevant_chunks(
                query=query,
                user_id=user_id,
                document_ids=document_ids,
            )
        except Exception:
            retrieved_chunks = []

        conversation_history = None
        if conversation_id:
            conversation = (
                self.db.query(Conversation)
                .filter(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
                .first()
            )
            if conversation:
                recent_messages = (
                    self.db.query(Message)
                    .filter(Message.conversation_id == conversation.id)
                    .order_by(Message.created_at.desc())
                    .limit(6)
                    .all()
                )
                conversation_history = [
                    {"role": m.role.value, "content": m.content} for m in reversed(recent_messages)
                ]

        knowledge_gap = self.detect_knowledge_gaps(user_id, query, retrieved_chunks)
        learner_context = self._build_learner_context(user_id)

        async for event in self.generate_answer_stream(
            query=query,
            retrieved_chunks=retrieved_chunks,
            conversation_history=conversation_history,
            language=language,
            user_context=learner_context,
        ):
            if event.get("type") == "done" and knowledge_gap:
                event["knowledge_gap"] = knowledge_gap
            yield event

    def _generate_local_answer(self, query: str, retrieved_chunks: List[Dict]) -> Dict:
        """Return a useful source-grounded answer without an LLM provider."""
        answer_lines = [
            "I could not reach the configured AI model, so I am answering from the most relevant uploaded source sections.",
        ]
        for index, chunk in enumerate(retrieved_chunks[:3], 1):
            preview = chunk["content"].strip()
            if len(preview) > 520:
                preview = preview[:520].rsplit(" ", 1)[0] + "..."
            answer_lines.append(f"[{index}] {preview}")

        answer_lines.append(
            "Use these cited sections as the basis for review, then ask a narrower follow-up question if needed."
        )

        return {
            "answer": "\n\n".join(answer_lines),
            "sources": retrieved_chunks,
            "citations": self._extract_citations(
                " ".join(f"[{i}]" for i in range(1, min(len(retrieved_chunks), 3) + 1)),
                retrieved_chunks,
            ),
            "confidence": self._calculate_confidence(retrieved_chunks),
            "model": "local-rag-fallback",
            "tokens_used": 0,
        }

    def _build_system_prompt(self, language: str = "en") -> str:
        """Build the system prompt based on language."""
        base_prompt = """You are an AI learning assistant that answers questions based ONLY on the provided document context.

IMPORTANT RULES:
1. Answer ONLY using information from the provided context
2. If the answer is not in the context, clearly state that you don't have enough information
3. Always cite your sources using [1], [2], etc. when referencing specific parts of the context
4. Be precise and factual - do not hallucinate or make up information
5. If you're uncertain about something, acknowledge the uncertainty
6. Keep answers clear and concise, but thorough enough to be helpful

When answering:
- Start with a direct answer if possible
- Provide supporting details from the context
- Use citations like [1], [2] to reference sources
- If multiple sources support a point, cite them all like [1][3]
- End with a brief summary if the answer is complex

Remember: Your goal is to help users learn from their uploaded materials, not to provide general knowledge."""

        # Add language-specific instructions
        if language == "uz":
            base_prompt += "\n\nJavoblarni o'zbek tilida bering."
        elif language == "ru":
            base_prompt += "\n\nОтвечайте на русском языке."

        return base_prompt

    def _extract_citations(self, answer: str, retrieved_chunks: List[Dict]) -> List[Dict]:
        """Extract and validate citations from the answer."""
        citations = []
        pattern = r"\[(\d+)\]"

        matches = re.findall(pattern, answer)
        seen = set()

        for match in matches:
            idx = int(match) - 1
            if idx < len(retrieved_chunks) and idx not in seen:
                chunk = retrieved_chunks[idx]
                citations.append(
                    {
                        "index": idx + 1,
                        "document_id": chunk["document_id"],
                        "document_title": chunk.get("document_title"),
                        "page_number": chunk.get("page_number"),
                        "section_title": chunk.get("section_title"),
                        "content": (
                            chunk["content"][:200] + "..."
                            if len(chunk["content"]) > 200
                            else chunk["content"]
                        ),
                    }
                )
                seen.add(idx)

        return citations

    def _calculate_confidence(self, retrieved_chunks: List[Dict]) -> str:
        """Calculate confidence level based on retrieval quality."""
        if not retrieved_chunks:
            return "low"

        avg_score = sum(c["score"] for c in retrieved_chunks) / len(retrieved_chunks)
        num_chunks = len(retrieved_chunks)

        # Thresholds calibrated to real cosine-similarity scores: strong matches
        # land around 0.6-0.67 and the unrelated-text floor is ~0.45, so the old
        # 0.7 "high" cutoff essentially never fired.
        if avg_score >= 0.6 and num_chunks >= 3:
            return "high"
        elif avg_score >= 0.5 and num_chunks >= 2:
            return "medium"
        else:
            return "low"

    def detect_knowledge_gaps(
        self,
        user_id: int,
        query: str,
        retrieved_chunks: List[Dict],
    ) -> Optional[Dict]:
        """
        Detect when the user's materials don't cover their question.

        This is a TRANSIENT hint shown in the chat UI only — it is never
        persisted. The Gaps Report is built from quiz performance instead
        (see services/gap_detection.py), because a chat query says nothing
        reliable about what the learner does or doesn't understand.

        Args:
            user_id: User ID
            query: The user's question
            retrieved_chunks: Retrieved chunks

        Returns:
            Coverage-hint info if the question looks substantive and the
            materials don't cover it, None otherwise.
        """
        # Greetings, acknowledgements, and meta-questions ("hi", "what",
        # "can you hear me") are not study questions — never flag them.
        stripped = query.strip()
        if len(stripped) < 20 or len(stripped.split()) < 4:
            return None

        if not retrieved_chunks:
            return {
                "topic": stripped,
                "description": "Your uploaded materials don't seem to cover this question.",
                "severity": "low",
                "recommendation": "Upload material on this topic to get grounded answers.",
            }

        avg_score = sum(c["score"] for c in retrieved_chunks) / len(retrieved_chunks)

        if avg_score < 0.25:
            return {
                "topic": stripped,
                "description": "Your materials only loosely match this question.",
                "severity": "low",
                "recommendation": "The answer may be incomplete — consider adding material on this topic.",
            }

        return None

    async def chat(
        self,
        user_id: int,
        query: str,
        conversation_id: Optional[int] = None,
        document_ids: Optional[List[int]] = None,
        language: str = "en",
    ) -> Dict:
        """
        Main chat endpoint that orchestrates retrieval and generation.

        Args:
            user_id: User ID
            query: User's question
            conversation_id: Optional conversation ID for context
            document_ids: Optional specific documents to search
            language: Response language

        Returns:
            Complete response with answer and metadata
        """
        # Retrieve relevant chunks
        try:
            retrieved_chunks = self.retrieve_relevant_chunks(
                query=query,
                user_id=user_id,
                document_ids=document_ids,
            )
        except Exception:
            # Retrieval failed (likely embedding API down) — fall back to no-chunks response
            logger.exception("Retrieval failed for user=%s; answering without sources", user_id)
            retrieved_chunks = []

        # Get conversation history if provided
        conversation_history = None
        if conversation_id:
            conversation = (
                self.db.query(Conversation)
                .filter(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
                .first()
            )
            if conversation:
                recent_messages = (
                    self.db.query(Message)
                    .filter(Message.conversation_id == conversation.id)
                    .order_by(Message.created_at.desc())
                    .limit(6)
                    .all()
                )
                conversation_history = [
                    {"role": m.role.value, "content": m.content} for m in reversed(recent_messages)
                ]

        # Detect knowledge gaps
        knowledge_gap = self.detect_knowledge_gaps(user_id, query, retrieved_chunks)

        # Generate answer
        try:
            response = self.generate_answer(
                query=query,
                retrieved_chunks=retrieved_chunks,
                conversation_history=conversation_history,
                language=language,
                user_context=self._build_learner_context(user_id),
            )
        except HTTPException:
            raise
        except Exception as e:
            # AI generation failed — return a friendly error message
            response = {
                "answer": f"I apologize, but I encountered an error processing your question: {str(e)[:200]}. Please try again or ask a different question.",
                "sources": retrieved_chunks,
                "citations": [],
                "confidence": "low",
                "model": self.model,
                "tokens_used": 0,
            }

        # Add knowledge gap info if detected
        if knowledge_gap:
            response["knowledge_gap"] = knowledge_gap

        return response


def get_rag_service(
    db=Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> RAGService:
    """Dependency for getting RAGService."""
    return RAGService(db, embedding_service)
