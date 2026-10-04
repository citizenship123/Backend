"""
Chat routes for RAG-based document Q&A.
All routes require authentication via JWT token.

Endpoints:
- POST /chat - Chat with documents (RAG-based Q&A)
- POST /chat/transcribe - Transcribe a voice message to text
- GET /conversations - List user's conversations
- GET /conversations/{conversation_id} - Get conversation details
- DELETE /conversations/{conversation_id} - Delete a conversation
"""

import json
import logging
from typing import Any, Dict, List, Literal, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, PositiveInt

from ..ai import (
    SUPPORTED_AUDIO_TYPES,
    TranscriptionService,
    get_transcription_service,
    normalize_audio_mime_type,
)
from ..config import settings
from ..database import get_db
from ..models.conversation import Conversation, Message
from ..models.user import User
from ..services.auth import get_current_user_required
from ..services.rag import RAGService, get_rag_service

router = APIRouter(prefix="/chat", tags=["Chat"])
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""

    query: str = Field(min_length=1, max_length=8000)
    document_ids: Optional[List[PositiveInt]] = Field(default=None, max_length=50)
    conversation_id: Optional[PositiveInt] = None
    language: Literal["en", "uz", "ru"] = "en"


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

    title: Optional[str] = Field(default=None, max_length=255)
    document_ids: Optional[List[PositiveInt]] = Field(default=None, max_length=50)


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user_required),
    rag_service: RAGService = Depends(get_rag_service),
    db=Depends(get_db),
):
    """
    Chat with your documents using RAG (Retrieval-Augmented Generation).

    Ask questions about your uploaded documents and get answers with citations.

    - **query**: Your question
    - **document_ids**: Optional IDs to search; otherwise searches all user documents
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
            conversation_history.append(
                {
                    "role": "user" if msg.role == "user" else "assistant",
                    "content": msg.content,
                }
            )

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
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chat could not be completed. Please try again.",
        ) from e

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

    # Note: chat "knowledge_gap" is only a transient hint for the UI
    # (e.g. "your materials don't cover this"). Persistent gaps in the
    # Gaps Report come exclusively from quiz performance analysis.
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


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user_required),
    rag_service: RAGService = Depends(get_rag_service),
    db=Depends(get_db),
):
    """
    Streaming version of /chat using Server-Sent Events (SSE).

    Emits `data: {...}` JSON events:
    - {"type": "delta", "text": "..."} — answer tokens as they are generated
    - {"type": "done", "citations": [...], "confidence": ..., "model": ...,
       "tokens_used": ..., "conversation_id": ..., "message_id": ...,
       "knowledge_gap": {...}?} — final metadata after the answer completes
    - {"type": "error", "detail": "..."} — if generation fails
    """
    # Get or create conversation (same rules as the non-streaming endpoint)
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
        doc_ids_json = None
        if request.document_ids:
            doc_ids_json = json.dumps({"document_ids": request.document_ids})
        conversation = Conversation(
            user_id=current_user.id,
            title=request.query[:50] + "..." if len(request.query) > 50 else request.query,
            context_documents=doc_ids_json,
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    async def event_generator():
        answer = ""
        meta: Dict[str, Any] = {}
        try:
            async for event in rag_service.chat_stream(
                user_id=current_user.id,
                query=request.query,
                conversation_id=conversation.id,
                document_ids=request.document_ids,
                language=request.language,
            ):
                if event.get("type") == "delta":
                    answer += event["text"]
                    yield f"data: {json.dumps({'type': 'delta', 'text': event['text']})}\n\n"
                elif event.get("type") == "done":
                    meta = event

            # Persist the exchange once the full answer is available
            user_message = Message(
                conversation_id=conversation.id,
                role="user",
                content=request.query,
            )
            db.add(user_message)

            assistant_message = Message(
                conversation_id=conversation.id,
                role="assistant",
                content=answer,
                sources=json.dumps(meta.get("sources", [])),
                retrieved_chunks=json.dumps(meta.get("citations", [])),
                confidence_score=0.8 if meta.get("confidence") == "high" else 0.5,
                model=meta.get("model", ""),
                token_count=meta.get("tokens_used", 0),
            )
            db.add(assistant_message)

            # Chat gap hints are transient UI info only — persistent gaps
            # come from quiz performance analysis, not chat queries.
            db.commit()

            done_payload = {
                "type": "done",
                "citations": meta.get("citations", []),
                "confidence": meta.get("confidence", "low"),
                "model": meta.get("model", ""),
                "tokens_used": meta.get("tokens_used", 0),
                "conversation_id": conversation.id,
                "message_id": assistant_message.id,
            }
            if meta.get("knowledge_gap"):
                done_payload["knowledge_gap"] = meta["knowledge_gap"]
            yield f"data: {json.dumps(done_payload)}\n\n"
        except Exception:
            db.rollback()
            logger.exception("Chat stream failed")
            error_payload = {
                "type": "error",
                "detail": "Chat could not be completed. Please try again.",
            }
            yield f"data: {json.dumps(error_payload)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


class TranscribeResponse(BaseModel):
    """Response body for the transcribe endpoint."""

    text: str


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_voice_message(
    audio: UploadFile = File(..., description="Recorded voice message"),
    language: str = Form("en", description="Expected language hint (en, uz, ru)"),
    current_user: User = Depends(get_current_user_required),
    transcription_service: TranscriptionService = Depends(get_transcription_service),
):
    """
    Transcribe a recorded voice message to text.

    The returned transcript can then be sent through the regular /chat or
    /chat/stream endpoints, so voice messages reuse the full RAG pipeline.

    - **audio**: The audio file (webm/ogg/mp4/wav/mp3 etc., as produced by MediaRecorder)
    - **language**: Expected language hint (en, uz, ru)
    """
    mime_type = normalize_audio_mime_type(audio.content_type)
    if mime_type not in SUPPORTED_AUDIO_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported audio type '{audio.content_type}'",
        )

    max_bytes = settings.max_audio_size_mb * 1024 * 1024
    audio_bytes = await audio.read(max_bytes + 1)
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Voice message exceeds the {settings.max_audio_size_mb}MB limit",
        )
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty audio file",
        )

    text = await transcription_service.transcribe(audio_bytes, mime_type, language)
    return TranscribeResponse(text=text)


@router.get("/conversations", response_model=List[Dict[str, Any]])
async def list_conversations(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user_required),
    db=Depends(get_db),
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
    db=Depends(get_db),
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
                "role": msg.role.value if hasattr(msg.role, "value") else msg.role,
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
    db=Depends(get_db),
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
