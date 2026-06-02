"""
RAG (Retrieval-Augmented Generation) service for document-based Q&A.
"""

import json
import re
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import Depends, HTTPException
from sqlalchemy import and_, func
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..models.document import Document, DocumentChunk, DocumentStatus
from ..models.user import User
from .embedding import EmbeddingService, get_embedding_service


class RAGService:
    """Service for RAG-based document Q&A."""

    def __init__(self, db: Session, embedding_service: EmbeddingService):
        self.db = db
        self.embedding_service = embedding_service
        self.provider = settings.ai_provider
        self.model = settings.openrouter_model if self.provider == "openrouter" else settings.openai_model
        self.api_key = settings.openrouter_api_key if self.provider == "openrouter" else settings.openai_api_key
        
        if self.provider == "openrouter":
            self.api_base = "https://openrouter.ai/api/v1"
        else:
            self.api_base = "https://api.openai.com/v1"

    def retrieve_relevant_chunks(
        self,
        query: str,
        user_id: int,
        k: int = 5,
        document_ids: Optional[List[int]] = None,
        min_score: float = 0.3,
    ) -> List[Dict]:
        """
        Retrieve relevant document chunks for a query using semantic search.

        Args:
            query: The user's question
            user_id: User ID for filtering documents
            k: Number of chunks to retrieve
            document_ids: Optional list of specific document IDs to search
            min_score: Minimum similarity score threshold

        Returns:
            List of chunks with metadata and scores
        """
        # Generate query embedding
        query_embedding = self.embedding_service.generate_embedding(query)

        # Build base query
        db_query = (
            self.db.query(
                DocumentChunk,
                DocumentChunk.embedding.cosine_distance(query_embedding).label("distance"),
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .filter(
                and_(
                    Document.user_id == user_id,
                    Document.status == DocumentStatus.COMPLETED,
                    DocumentChunk.embedding.isnot(None),
                )
            )
        )

        # Filter by specific documents if provided
        if document_ids:
            db_query = db_query.filter(DocumentChunk.document_id.in_(document_ids))

        # Order by similarity (lower distance = more similar)
        db_query = db_query.order_by(func.lower("distance")).limit(k * 2)

        results = db_query.all()

        # Filter by minimum score and format results
        relevant_chunks = []
        for chunk, distance in results:
            # Convert distance to similarity score (1 - distance)
            score = 1.0 - distance

            if score >= min_score:
                relevant_chunks.append(
                    {
                        "id": chunk.id,
                        "content": chunk.content,
                        "document_id": chunk.document_id,
                        "document_title": chunk.document.title if chunk.document else None,
                        "chunk_index": chunk.chunk_index,
                        "page_number": chunk.page_number,
                        "section_title": chunk.section_title,
                        "score": round(score, 4),
                    }
                )

        return relevant_chunks[:k]

    def generate_answer(
        self,
        query: str,
        retrieved_chunks: List[Dict],
        conversation_history: Optional[List[Dict]] = None,
        language: str = "en",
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
        # Build context from chunks
        context_parts = []
        for i, chunk in enumerate(retrieved_chunks, 1):
            source_info = ""
            if chunk.get("document_title"):
                source_info = f" (Source: {chunk['document_title']}"
                if chunk.get("page_number"):
                    source_info += f", p. {chunk['page_number']}"
                source_info += ")"
            context_parts.append(
                f"[{i}]{source_info}\n{chunk['content']}"
            )

        context = "\n\n".join(context_parts)

        # Build system prompt
        system_prompt = self._build_system_prompt(language)

        # Build user prompt
        user_prompt = f"""Context information from documents:
{context}

Question: {query}

Based on the provided context, please answer the question. If the answer cannot be found in the context, please say so clearly."""

        # Build messages
        messages = [
            {"role": "system", "content": system_prompt},
        ]

        # Add conversation history if provided
        if conversation_history:
            messages.extend(conversation_history[-6:])  # Last 6 messages

        messages.append({"role": "user", "content": user_prompt})

        # Call AI API
        try:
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
                "messages": messages,
                "temperature": 0.3,
                "max_tokens": settings.openai_max_tokens
            }

            with httpx.Client() as client:
                response = client.post(
                    f"{self.api_base}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=120.0
                )
                response.raise_for_status()
                data = response.json()
                
                answer = data["choices"][0]["message"]["content"]
                tokens_used = data.get("usage", {}).get("total_tokens", 0)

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

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate answer: {str(e)}",
            )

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

    def _extract_citations(
        self, answer: str, retrieved_chunks: List[Dict]
    ) -> List[Dict]:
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
                        "content": chunk["content"][:200] + "..."
                        if len(chunk["content"]) > 200
                        else chunk["content"],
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

        if avg_score >= 0.7 and num_chunks >= 3:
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
        Detect if there's a knowledge gap based on poor retrieval.

        Args:
            user_id: User ID
            query: The user's question
            retrieved_chunks: Retrieved chunks

        Returns:
            Knowledge gap info if detected, None otherwise
        """
        if not retrieved_chunks:
            return {
                "topic": query,
                "description": f"No relevant information found for: {query}",
                "severity": "high",
                "recommendation": "Consider uploading more materials on this topic.",
            }

        avg_score = sum(c["score"] for c in retrieved_chunks) / len(retrieved_chunks)

        if avg_score < 0.4:
            return {
                "topic": query,
                "description": f"Weak understanding detected for: {query}",
                "severity": "medium",
                "recommendation": "Review related materials or ask for clarification.",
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
        retrieved_chunks = self.retrieve_relevant_chunks(
            query=query,
            user_id=user_id,
            document_ids=document_ids,
        )

        # Get conversation history if provided
        conversation_history = None
        if conversation_id:
            # TODO: Fetch from database
            pass

        # Detect knowledge gaps
        knowledge_gap = self.detect_knowledge_gaps(user_id, query, retrieved_chunks)

        # Generate answer
        response = self.generate_answer(
            query=query,
            retrieved_chunks=retrieved_chunks,
            conversation_history=conversation_history,
            language=language,
        )

        # Add knowledge gap info if detected
        if knowledge_gap:
            response["knowledge_gap"] = knowledge_gap

        return response


def get_rag_service(
    db = Depends(get_db),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> RAGService:
    """Dependency for getting RAGService."""
    return RAGService(db, embedding_service)