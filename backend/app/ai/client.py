"""
Shared chat-completions client for the configured AI provider.

All providers (Gemini, OpenAI) are reached through the same
OpenAI-compatible API, so services should call this module instead of
hand-rolling httpx requests.
"""

import asyncio
import json
import logging
import logging.handlers
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

_MAX_ATTEMPTS = 4
_RETRYABLE_STATUS = frozenset({429, 502, 503, 504})
_MAX_RETRY_DELAY_SECONDS = 15.0


def retry_delay(error: httpx.HTTPError, attempt: int) -> float:
    if isinstance(error, httpx.HTTPStatusError):
        try:
            retry_after = float(error.response.headers.get("retry-after", ""))
        except ValueError:
            retry_after = None
        if retry_after is not None and retry_after >= 0:
            return min(retry_after, _MAX_RETRY_DELAY_SECONDS)
    return min(2.0**attempt, _MAX_RETRY_DELAY_SECONDS)


def is_transient_error(error: httpx.HTTPError) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in _RETRYABLE_STATUS
    return isinstance(error, (httpx.ConnectError, httpx.RemoteProtocolError))


def _should_retry(error: httpx.HTTPError, attempt: int) -> bool:
    return attempt + 1 < _MAX_ATTEMPTS and is_transient_error(error)


# Dedicated JSONL log of call metadata only. User prompts and answers are private.
_llm_log = logging.getLogger("ilm_ai.llm_calls")
if not _llm_log.handlers:
    _llm_log.setLevel(logging.INFO)
    _llm_log.propagate = False
    try:
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        # Rotated so call metadata cannot fill the disk: 5 MB live plus 3 archives.
        _llm_log.addHandler(
            logging.handlers.RotatingFileHandler(
                log_dir / "llm_calls.jsonl",
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
        )
    except OSError:  # read-only filesystem — fall back to app logger only
        _llm_log.addHandler(logging.NullHandler())


class AIClientError(RuntimeError):
    """Raised when a chat completion cannot be produced."""


def _log_call(
    payload: Dict[str, Any],
    latency_ms: int,
    *,
    usage: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> None:
    """Record operational metadata without user or provider message bodies."""
    usage = usage or {}
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provider": settings.ai_provider,
        "model": payload.get("model"),
        "temperature": payload.get("temperature"),
        "latency_ms": latency_ms,
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "error_type": error,
    }
    try:
        _llm_log.info(json.dumps(record, ensure_ascii=False, default=str))
    except (OSError, TypeError, ValueError):  # logging must never break the call path
        logger.exception("Could not write LLM call metadata")
    logger.info(
        "llm_call model=%s latency_ms=%s total_tokens=%s error=%s",
        payload.get("model"),
        latency_ms,
        usage.get("total_tokens"),
        error or "-",
    )


def _build_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }


def chat_completion_with_usage(
    messages: List[Dict[str, str]],
    *,
    temperature: float = 0.7,
    max_tokens: int = 4000,
    response_format: Optional[Dict[str, Any]] = None,
    timeout: float = 60.0,
    model: Optional[str] = None,
) -> Tuple[str, int]:
    """Run a chat completion; return the assistant content and total token count.

    Raises AIClientError when no API key is configured or the provider
    returns no usable content, and httpx.HTTPError on transport or status
    failures — callers decide their own fallback.
    """
    if not settings.ai_api_key:
        raise AIClientError(f"No API key configured for provider '{settings.ai_provider}'")

    payload: Dict[str, Any] = {
        "model": model or settings.ai_chat_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format is not None:
        payload["response_format"] = response_format

    started = time.perf_counter()
    try:
        with httpx.Client() as client:
            for attempt in range(_MAX_ATTEMPTS):
                try:
                    response = client.post(
                        f"{settings.ai_api_base}/chat/completions",
                        headers=_build_headers(),
                        json=payload,
                        timeout=timeout,
                    )
                    response.raise_for_status()
                    break
                except httpx.HTTPError as error:
                    if not _should_retry(error, attempt):
                        raise
                    delay = retry_delay(error, attempt)
                    logger.warning("AI provider temporarily unavailable; retrying in %.1fs", delay)
                    time.sleep(delay)
            data = response.json()
    except httpx.HTTPError as e:
        _log_call(payload, round((time.perf_counter() - started) * 1000), error=type(e).__name__)
        raise
    except ValueError as e:
        # A 2xx response whose body is not JSON.
        _log_call(payload, round((time.perf_counter() - started) * 1000), error="MalformedResponse")
        raise AIClientError("AI response was not valid JSON") from e
    latency_ms = round((time.perf_counter() - started) * 1000)

    usage = (data.get("usage") if isinstance(data, dict) else None) or {}
    try:
        content = data["choices"][0]["message"].get("content")
    except (KeyError, IndexError, TypeError, AttributeError) as e:
        _log_call(payload, latency_ms, usage=usage, error="MalformedResponse")
        raise AIClientError(f"Malformed AI response: {type(e).__name__}") from e

    _log_call(payload, latency_ms, usage=usage)

    if not content:
        # Thinking models can burn the whole token budget on reasoning
        raise AIClientError("AI returned empty content (token budget may be too small)")

    return content, usage.get("total_tokens", 0)


def chat_completion(
    messages: List[Dict[str, str]],
    *,
    temperature: float = 0.7,
    max_tokens: int = 4000,
    response_format: Optional[Dict[str, Any]] = None,
    timeout: float = 60.0,
    model: Optional[str] = None,
) -> str:
    """Run a chat completion and return the assistant message content.

    Same contract and errors as chat_completion_with_usage.
    """
    content, _total_tokens = chat_completion_with_usage(
        messages,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=response_format,
        timeout=timeout,
        model=model,
    )
    return content


async def stream_chat_completion(
    messages: List[Dict[str, str]],
    *,
    temperature: float = 0.7,
    max_tokens: int = 4000,
    timeout: float = 60.0,
    model: Optional[str] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """Stream a chat completion as server-sent events.

    Yields {"type": "delta", "text": str} per token and a final
    {"type": "usage", "total_tokens": int}. Raises on transport errors —
    callers own their fallback strategy.
    """
    if not settings.ai_api_key:
        raise AIClientError(f"No API key configured for provider '{settings.ai_provider}'")

    payload: Dict[str, Any] = {
        "model": model or settings.ai_chat_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }

    started = time.perf_counter()
    total_tokens = 0
    try:
        async with httpx.AsyncClient() as client:
            for attempt in range(_MAX_ATTEMPTS):
                emitted_text = False
                try:
                    async with client.stream(
                        "POST",
                        f"{settings.ai_api_base}/chat/completions",
                        headers=_build_headers(),
                        json=payload,
                        timeout=timeout,
                    ) as response:
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            data = line[len("data: ") :].strip()
                            if data == "[DONE]":
                                break
                            try:
                                event = json.loads(data)
                            except json.JSONDecodeError:
                                continue
                            if event.get("usage"):
                                total_tokens = event["usage"].get("total_tokens", 0)
                            choices = event.get("choices") or []
                            if not choices:
                                continue
                            delta = (choices[0].get("delta") or {}).get("content")
                            if delta:
                                emitted_text = True
                                yield {"type": "delta", "text": delta}
                    break
                except httpx.HTTPError as error:
                    # Retrying after a delta would duplicate text in the user's answer.
                    if emitted_text or not _should_retry(error, attempt):
                        raise
                    delay = retry_delay(error, attempt)
                    logger.warning("AI stream temporarily unavailable; retrying in %.1fs", delay)
                    await asyncio.sleep(delay)
    except httpx.HTTPError as e:
        _log_call(payload, round((time.perf_counter() - started) * 1000), error=type(e).__name__)
        raise

    _log_call(
        payload,
        round((time.perf_counter() - started) * 1000),
        usage={"total_tokens": total_tokens},
    )
    yield {"type": "usage", "total_tokens": total_tokens}
