"""
Chat routes for RAG-based document Q&A.
All routes require authentication via JWT token.

Endpoints:
- POST /chat - Chat with documents (RAG-based Q&A)
- GET /conversations - List user's conversations
- GET /conversations/{conversation_id} - Get conversation details
- DELETE /conversations/{conversation_id} - Delete a conversation
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.conversation import Conversation, Message
from ..models.user import User
from ..services.auth import get_current_user_required
from ..services.rag import RAGService, get_rag_service

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""
    query: str
    document_ids: Optional[List[int]] = None
    conversation_id: Optional[int] = None
    language: str = "en"


class ChatResponse(BaseModel):
    """Response body for chat endpoint."""
    answer: str
    sources: List[Dict[str, Any]]
    citations: List[Dict[str, Any]]
    confidence: str
    model: str
    tokens_used: int
    conversation_id: int
    message_id: int
    knowledge_gap: Optional[Dict[str, Any]] = None


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""
    title: Optional[str] = None
    document_ids: Optional[List[int]] = None


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user_required),
    rag_service: RAGService = Depends(get_rag_service),
    db = Depends(get_db),
):
    """
    Chat with your documents using RAG (Retrieval-Augmented Generation).

    Ask questions about your uploaded documents and get answers with citations.

    - **query**: Your question
    - **document_ids**: Optional list of document IDs to search (if not provided, searches all user documents)
    - **conversation_id**: Optional conversation ID to continue a conversation
    - **language**: Response language (en, uz, ru)

    Returns:
    - **answer**: The AI-generated answer
    - **sources**: The document chunks used to generate the answer
    - **citations**: Extracted citations with document references
    - **confidence**: Confidence level (high, medium, low)
    - **model**: The AI model used
    - **tokens_used**: Number of tokens used
    - **conversation_id**: The conversation ID (new or existing)
    - **message_id**: The message ID
    - **knowledge_gap**: Optional knowledge gap detection
    """
    # Get or create conversation
    conversation = None
    if request.conversation_id:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == request.conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found",
            )
    else:
        # Create new conversation
        doc_ids_json = None
        if request.document_ids:
            import json
            doc_ids_json = json.dumps({"document_ids": request.document_ids})
        conversation = Conversation(
            user_id=current_user.id,
            title=request.query[:50] + "..." if len(request.query) > 50 else request.query,
            context_documents=doc_ids_json,
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # Get conversation history (for context)
    conversation_history = []
    if conversation:
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(6)  # Last 3 exchanges (user + assistant)
            .all()
        )
        # Build conversation history for AI context
        for msg in reversed(messages):
            conversation_history.append({
                "role": "user" if msg.role == "user" else "assistant",
                "content": msg.content,
            })

    # Generate answer using RAG
    try:
        response = await rag_service.chat(
            user_id=current_user.id,
            query=request.query,
            conversation_id=conversation.id if conversation else None,
            document_ids=request.document_ids,
            language=request.language,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(e)[:300]}",
        )

    # Save user message
    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.query,
    )
    db.add(user_message)

    # Save assistant message
    import json as json_lib
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=response["answer"],
        sources=json_lib.dumps(response.get("sources", [])),
        retrieved_chunks=json_lib.dumps(response.get("citations", [])),
        confidence_score=0.8 if response.get("confidence") == "high" else 0.5,
        model=response.get("model", ""),
        token_count=response.get("tokens_used", 0),
    )
    db.add(assistant_message)

    # Save knowledge gap if detected
    if "knowledge_gap" in response:
        from ..models.learning import KnowledgeGap
        gap = KnowledgeGap(
            user_id=current_user.id,
            topic=response["knowledge_gap"]["topic"][:255],
            description=response["knowledge_gap"]["description"],
            severity=response["knowledge_gap"]["severity"],
            evidence=response["knowledge_gap"]["recommendation"],
        )
        db.add(gap)

    db.commit()

    return ChatResponse(
        answer=response["answer"],
        sources=response["sources"],
        citations=response["citations"],
        confidence=response["confidence"],
        model=response["model"],
        tokens_used=response["tokens_used"],
        conversation_id=conversation.id,
        message_id=assistant_message.id,
        knowledge_gap=response.get("knowledge_gap"),
    )


@router.get("/conversations", response_model=List[Dict[str, Any]])
async def list_conversations(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user_required),
    db = Depends(get_db),
):
    """
    List the authenticated user's conversations.

    Returns conversations ordered by most recent.
    """
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": conv.id,
            "title": conv.title,
            "created_at": conv.created_at,
            "updated_at": conv.updated_at,
            "message_count": conv.message_count,
        }
        for conv in conversations
    ]


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user_required),
    db = Depends(get_db),
):
    """
    Get a specific conversation with all messages.
    """
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
        .all()
    )

    return {
        "conversation": {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
        },
        "messages": [
            {
                "id": msg.id,
                "role": msg.role.value if hasattr(msg.role, 'value') else msg.role,
                "content": msg.content,
                "created_at": msg.created_at.isoformat() if msg.created_at else None,
                "sources": msg.sources,
                "retrieved_chunks": msg.retrieved_chunks,
                "model": msg.model,
                "confidence_score": msg.confidence_score,
            }
            for msg in messages
        ],
    }


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user_required),
    db = Depends(get_db),
):
    """
    Delete a conversation and all its messages.
    """
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Delete messages (cascade should handle this, but being explicit)
    db.query(Message).filter(Message.conversation_id == conversation_id).delete()

    # Delete conversation
    db.delete(conversation)
    db.commit()