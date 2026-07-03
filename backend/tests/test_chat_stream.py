"""
Tests for the streaming chat endpoint (/chat/stream) and RAGService.chat_stream.

External AI calls are blocked in tests (see conftest), so these exercise the
local fallback path: the full answer arrives as a single delta, followed by a
done event with metadata.
"""

import asyncio
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Captured at import time, before conftest's block_external_ai_calls patches it.
# TestClient is built on httpx.Client, so SSE endpoint tests need the real send.
_REAL_CLIENT_SEND = httpx.Client.send

from app.database import get_db
from app.models.conversation import Conversation, Message
from app.routes.chat import router as chat_router
from app.services.auth import get_current_user_required
from app.services.rag import RAGService, get_rag_service


def collect_events(agen):
    """Drain an async generator into a list from sync test code."""

    async def _collect():
        return [event async for event in agen]

    return asyncio.run(_collect())


class TestRAGServiceChatStream:
    def test_stream_yields_deltas_then_done(
        self, db_session, test_user, test_document, embedding_service_mock
    ):
        service = RAGService(db_session, embedding_service_mock)
        events = collect_events(
            service.chat_stream(user_id=test_user.id, query="What is machine learning?")
        )

        deltas = [e for e in events if e["type"] == "delta"]
        done_events = [e for e in events if e["type"] == "done"]

        assert deltas, "expected at least one delta event"
        assert len(done_events) == 1, "expected exactly one done event"
        assert done_events[0] is events[-1], "done must be the final event"

        done = done_events[0]
        streamed_answer = "".join(d["text"] for d in deltas)
        assert done["answer"] == streamed_answer
        assert "citations" in done
        assert "confidence" in done
        assert "model" in done

    def test_stream_without_documents_reports_no_sources(
        self, db_session, test_user, embedding_service_mock
    ):
        service = RAGService(db_session, embedding_service_mock)
        events = collect_events(
            service.chat_stream(user_id=test_user.id, query="What is quantum physics?")
        )

        done = events[-1]
        assert done["type"] == "done"
        assert done["sources"] == []
        assert done["confidence"] == "low"
        # No retrieval results → knowledge gap should be reported
        assert "knowledge_gap" in done


class TestChatStreamEndpoint:
    @pytest.fixture
    def client(self, db_session, test_user, embedding_service_mock, monkeypatch):
        # Restore the real httpx.Client.send for TestClient's in-process
        # transport; the AI provider stays unreachable (AsyncClient is still
        # blocked and the service runs without an API key).
        monkeypatch.setattr(httpx.Client, "send", _REAL_CLIENT_SEND)

        rag_service = RAGService(db_session, embedding_service_mock)
        rag_service.api_key = None

        app = FastAPI()
        app.include_router(chat_router)
        app.dependency_overrides[get_db] = lambda: db_session
        app.dependency_overrides[get_current_user_required] = lambda: test_user
        app.dependency_overrides[get_rag_service] = lambda: rag_service
        return TestClient(app)

    @staticmethod
    def parse_sse(text):
        events = []
        for block in text.split("\n\n"):
            for line in block.split("\n"):
                if line.startswith("data: "):
                    events.append(json.loads(line[len("data: ") :]))
        return events

    def test_stream_endpoint_returns_sse_and_persists_messages(
        self, client, db_session, test_user, test_document
    ):
        response = client.post(
            "/chat/stream",
            json={"query": "What is machine learning?", "language": "en"},
        )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        events = self.parse_sse(response.text)
        deltas = [e for e in events if e["type"] == "delta"]
        done_events = [e for e in events if e["type"] == "done"]

        assert deltas
        assert len(done_events) == 1
        done = done_events[0]
        assert done["conversation_id"]
        assert done["message_id"]

        # Conversation and both messages must be persisted
        conversation = (
            db_session.query(Conversation)
            .filter(Conversation.id == done["conversation_id"])
            .first()
        )
        assert conversation is not None
        assert conversation.user_id == test_user.id

        messages = (
            db_session.query(Message)
            .filter(Message.conversation_id == conversation.id)
            .order_by(Message.created_at)
            .all()
        )
        roles = [m.role.value if hasattr(m.role, "value") else m.role for m in messages]
        assert "user" in roles and "assistant" in roles

        assistant = next(
            m
            for m in messages
            if (m.role.value if hasattr(m.role, "value") else m.role) == "assistant"
        )
        assert assistant.content == "".join(d["text"] for d in deltas)

    def test_stream_endpoint_rejects_foreign_conversation(self, client):
        response = client.post(
            "/chat/stream",
            json={"query": "hello", "conversation_id": 999999},
        )
        assert response.status_code == 404
