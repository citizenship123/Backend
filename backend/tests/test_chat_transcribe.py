"""
Tests for the voice message transcription endpoint (/chat/transcribe) and
TranscriptionService provider handling.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

# Captured at import time, before conftest's block_external_ai_calls patches it.
_REAL_CLIENT_SEND = httpx.Client.send

from app.ai import (
    TranscriptionService,
    get_transcription_service,
    normalize_audio_mime_type,
)
from app.config import settings
from app.database import get_db
from app.routes.chat import router as chat_router
from app.services.auth import get_current_user_required


class TestNormalizeAudioMimeType:
    def test_strips_codec_suffix(self):
        assert normalize_audio_mime_type("audio/webm;codecs=opus") == "audio/webm"

    def test_lowercases_and_trims(self):
        assert normalize_audio_mime_type(" Audio/OGG ") == "audio/ogg"

    def test_handles_none(self):
        assert normalize_audio_mime_type(None) == ""


class TestTranscriptionService:
    def test_missing_api_key_raises_503(self, monkeypatch):
        service = TranscriptionService()
        service.api_key = None
        with pytest.raises(HTTPException) as exc:
            asyncio.run(service.transcribe(b"audio", "audio/webm"))
        assert exc.value.status_code == 503

    def test_unsupported_provider_raises_501(self):
        service = TranscriptionService()
        service.api_key = "test-key"
        service.provider = "some-other-provider"
        with pytest.raises(HTTPException) as exc:
            asyncio.run(service.transcribe(b"audio", "audio/webm"))
        assert exc.value.status_code == 501


class TestTranscribeEndpoint:
    @pytest.fixture
    def transcription_mock(self):
        mock = MagicMock(spec=TranscriptionService)
        mock.transcribe = AsyncMock(return_value="What is machine learning?")
        return mock

    @pytest.fixture
    def client(self, db_session, test_user, transcription_mock, monkeypatch):
        monkeypatch.setattr(httpx.Client, "send", _REAL_CLIENT_SEND)

        app = FastAPI()
        app.include_router(chat_router)
        app.dependency_overrides[get_db] = lambda: db_session
        app.dependency_overrides[get_current_user_required] = lambda: test_user
        app.dependency_overrides[get_transcription_service] = lambda: transcription_mock
        return TestClient(app)

    def test_transcribes_audio_and_returns_text(self, client, transcription_mock):
        response = client.post(
            "/chat/transcribe",
            files={"audio": ("voice.webm", b"fake-audio-bytes", "audio/webm;codecs=opus")},
            data={"language": "en"},
        )

        assert response.status_code == 200
        assert response.json() == {"text": "What is machine learning?"}
        # Codec suffix must be stripped before reaching the provider
        transcription_mock.transcribe.assert_awaited_once_with(
            b"fake-audio-bytes", "audio/webm", "en"
        )

    def test_rejects_unsupported_content_type(self, client, transcription_mock):
        response = client.post(
            "/chat/transcribe",
            files={"audio": ("voice.txt", b"not audio", "text/plain")},
        )
        assert response.status_code == 415
        transcription_mock.transcribe.assert_not_awaited()

    def test_rejects_empty_audio(self, client, transcription_mock):
        response = client.post(
            "/chat/transcribe",
            files={"audio": ("voice.webm", b"", "audio/webm")},
        )
        assert response.status_code == 400
        transcription_mock.transcribe.assert_not_awaited()

    def test_rejects_oversized_audio(self, client, transcription_mock, monkeypatch):
        monkeypatch.setattr(settings, "max_audio_size_mb", 1)
        response = client.post(
            "/chat/transcribe",
            files={"audio": ("voice.webm", b"x" * (1024 * 1024 + 1), "audio/webm")},
        )
        assert response.status_code == 413
        transcription_mock.transcribe.assert_not_awaited()
