"""Provider retries must recover brief throttling without duplicating streamed text."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

from app.ai import client as ai_client


@pytest.fixture(autouse=True)
def configured_provider(monkeypatch):
    monkeypatch.setattr(
        ai_client,
        "settings",
        SimpleNamespace(
            ai_api_key="test-key",
            ai_api_base="https://provider.test",
            ai_chat_model="test-model",
            ai_provider="gemini",
        ),
    )
    monkeypatch.setattr(ai_client, "_log_call", lambda *_args, **_kwargs: None)


def test_retry_helpers_keep_embedding_client_contract():
    request = httpx.Request("POST", "https://provider.test/chat/completions")
    response = httpx.Response(429, request=request, headers={"retry-after": "120"})
    error = httpx.HTTPStatusError("throttled", request=request, response=response)
    assert ai_client.is_transient_error(error)
    assert ai_client.retry_delay(error, 0) == ai_client._MAX_RETRY_DELAY_SECONDS


def test_stream_retries_429_before_first_token(monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(
            200,
            text='data: {"choices":[{"delta":{"content":"OK"}}]}\n\n'
            'data: {"usage":{"total_tokens":2},"choices":[]}\n\n'
            "data: [DONE]\n\n",
        )

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(ai_client.httpx, "AsyncClient", lambda: real_client(transport=transport))

    async def collect():
        return [
            event
            async for event in ai_client.stream_chat_completion([{"role": "user", "content": "hi"}])
        ]

    assert asyncio.run(collect()) == [
        {"type": "delta", "text": "OK"},
        {"type": "usage", "total_tokens": 2},
    ]
    assert len(requests) == 2


def test_stream_does_not_retry_after_text(monkeypatch):
    requests = []

    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"choices":[{"delta":{"content":"O"}}]}\n\n'
            raise httpx.ReadError("connection dropped")

        async def aclose(self):
            pass

    def respond(request):
        requests.append(request)
        return httpx.Response(200, stream=BrokenStream())

    real_client = httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(ai_client.httpx, "AsyncClient", lambda: real_client(transport=transport))
    events = []

    async def collect():
        async for event in ai_client.stream_chat_completion([{"role": "user", "content": "hi"}]):
            events.append(event)

    with pytest.raises(httpx.ReadError):
        asyncio.run(collect())
    assert events == [{"type": "delta", "text": "O"}]
    assert len(requests) == 1


def test_non_streaming_retries_429(monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "OK"}}], "usage": {"total_tokens": 2}},
        )

    real_client = httpx.Client
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(ai_client.httpx, "Client", lambda: real_client(transport=transport))

    assert ai_client.chat_completion_with_usage([{"role": "user", "content": "hi"}]) == ("OK", 2)
    assert len(requests) == 2
