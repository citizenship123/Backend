"""
Audio transcription service for voice messages.

Converts recorded audio into text using the configured AI provider, so the
transcript can flow through the existing RAG chat pipeline unchanged:

- gemini: native generateContent endpoint with inline audio data (handles the
  webm/ogg/mp4 blobs browsers produce via MediaRecorder).
- openai: Whisper via the /audio/transcriptions endpoint.
"""

import base64
import logging
from typing import Optional

import httpx
from fastapi import HTTPException, status

from ..config import settings

logger = logging.getLogger(__name__)

# MIME types browsers commonly produce with MediaRecorder, plus standard
# audio formats. Codec suffixes (e.g. "audio/webm;codecs=opus") are stripped
# before checking against this set.
SUPPORTED_AUDIO_TYPES = {
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/aac",
    "audio/x-m4a",
    "audio/flac",
    "video/webm",  # some browsers label audio-only recordings as video/webm
}

GEMINI_NATIVE_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

TRANSCRIBE_TIMEOUT_SECONDS = 60.0

# Human-readable language names for the transcription prompt.
_LANGUAGE_NAMES = {"en": "English", "uz": "Uzbek", "ru": "Russian"}


def normalize_audio_mime_type(content_type: Optional[str]) -> str:
    """Strip codec parameters from a MIME type (e.g. 'audio/webm;codecs=opus')."""
    return (content_type or "").split(";")[0].strip().lower()


def _upstream_error_to_http(error: httpx.HTTPStatusError) -> HTTPException:
    """Map an upstream provider error to a user-meaningful HTTP error."""
    if error.response.status_code == 429:
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "The AI service is busy right now (rate limit reached). "
                "Wait a few seconds and try again."
            ),
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Transcription failed: AI provider returned an error",
    )


class TranscriptionService:
    """Transcribes audio to text using the configured AI provider."""

    def __init__(self):
        self.provider = settings.ai_provider
        self.api_key = settings.ai_api_key
        self.api_base = settings.ai_api_base
        self.model = settings.ai_chat_model

    async def transcribe(
        self,
        audio_bytes: bytes,
        mime_type: str,
        language: str = "en",
    ) -> str:
        """
        Transcribe audio bytes to text.

        Args:
            audio_bytes: Raw audio file content.
            mime_type: Normalized audio MIME type (no codec suffix).
            language: Expected language hint (en, uz, ru).

        Returns:
            The transcribed text.

        Raises:
            HTTPException: If transcription is unavailable or fails.
        """
        if not self.api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Transcription unavailable: AI provider API key is not configured",
            )

        if self.provider == "gemini":
            return await self._transcribe_gemini(audio_bytes, mime_type, language)
        if self.provider == "openai":
            return await self._transcribe_openai(audio_bytes, mime_type, language)

        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=f"Audio transcription is not supported for provider '{self.provider}'",
        )

    async def _transcribe_gemini(self, audio_bytes: bytes, mime_type: str, language: str) -> str:
        """Transcribe using Gemini's native generateContent with inline audio."""
        language_name = _LANGUAGE_NAMES.get(language, "the spoken language")
        prompt = (
            "Transcribe this audio recording verbatim. "
            f"The speaker is most likely speaking {language_name}. "
            "Return only the transcribed text with no commentary, labels, or quotes."
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": base64.b64encode(audio_bytes).decode("ascii"),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }

        try:
            async with httpx.AsyncClient(timeout=TRANSCRIBE_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{GEMINI_NATIVE_API_BASE}/models/{self.model}:generateContent",
                    headers={"x-goog-api-key": self.api_key},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as e:
            logger.error("Gemini transcription failed: HTTP %s", e.response.status_code)
            raise _upstream_error_to_http(e)
        except httpx.HTTPError as e:
            logger.exception("Gemini transcription request error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Transcription failed: could not reach AI provider",
            )

        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts).strip()
        except (KeyError, IndexError):
            text = ""

        if not text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Could not transcribe the audio. Please try speaking again.",
            )
        return text

    async def _transcribe_openai(self, audio_bytes: bytes, mime_type: str, language: str) -> str:
        """Transcribe using OpenAI Whisper (/audio/transcriptions)."""
        extension = mime_type.split("/")[-1].replace("x-", "") or "webm"
        files = {"file": (f"voice.{extension}", audio_bytes, mime_type)}
        form = {"model": "whisper-1"}
        if language in _LANGUAGE_NAMES:
            form["language"] = language

        try:
            async with httpx.AsyncClient(timeout=TRANSCRIBE_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    f"{self.api_base}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    data=form,
                    files=files,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as e:
            logger.error("Whisper transcription failed: HTTP %s", e.response.status_code)
            raise _upstream_error_to_http(e)
        except httpx.HTTPError as e:
            logger.exception("Whisper transcription request error")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Transcription failed: could not reach AI provider",
            )

        text = (data.get("text") or "").strip()
        if not text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Could not transcribe the audio. Please try speaking again.",
            )
        return text


def get_transcription_service() -> TranscriptionService:
    """FastAPI dependency for the transcription service."""
    return TranscriptionService()
