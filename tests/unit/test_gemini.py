import json

import httpx
import pytest
from pydantic import SecretStr

from rolefit.llm.gemini import MAX_RESPONSE_BYTES, GeminiProvider
from rolefit.llm.provider import LLMError, LLMRequest

KEY = "test-key-value"
REQUEST = LLMRequest("Be brief.", '{"job": 1}', {"type": "object"})


def make_provider(handler) -> GeminiProvider:
    return GeminiProvider(SecretStr(KEY), "gemini-test", httpx.MockTransport(handler))


def reply(status: str = "completed", text: str = "{}") -> httpx.Response:
    steps = [
        {"type": "thought", "summary": []},
        {"type": "model_output", "content": [{"type": "text", "text": text}]},
    ]
    return httpx.Response(200, json={"status": status, "steps": steps})


def test_sends_a_stateless_structured_request():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return reply(text='{"ok": true}')

    assert make_provider(handler).generate(REQUEST, timeout=5) == '{"ok": true}'
    body = json.loads(sent[0].content)
    assert body["store"] is False
    assert body["system_instruction"] == "Be brief."
    assert body["input"] == '{"job": 1}'
    assert body["response_format"]["schema"] == {"type": "object"}
    assert "tools" not in body
    assert sent[0].headers["x-goog-api-key"] == KEY
    assert KEY not in str(sent[0].url)


@pytest.mark.parametrize(
    ("status", "reason", "retryable"),
    [
        (400, "provider_error", False),
        (403, "provider_error", False),
        (408, "provider_error", True),
        (429, "rate_limited", True),
        (503, "provider_error", True),
    ],
)
def test_http_errors_are_classified(status, reason, retryable):
    provider = make_provider(lambda request: httpx.Response(status, text=KEY))

    with pytest.raises(LLMError) as caught:
        provider.generate(REQUEST, timeout=5)

    assert (caught.value.reason, caught.value.retryable) == (reason, retryable)
    assert KEY not in str(caught.value)


@pytest.mark.parametrize(("header", "expected"), [("7", 7), ("soon", None)])
def test_retry_after_is_read_when_it_is_a_number(header, expected):
    provider = make_provider(
        lambda request: httpx.Response(429, headers={"Retry-After": header})
    )

    with pytest.raises(LLMError) as caught:
        provider.generate(REQUEST, timeout=5)
    assert caught.value.retry_after == expected


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (httpx.ReadTimeout("slow"), "timeout"),
        (httpx.ConnectError("down"), "provider_error"),
    ],
)
def test_network_failures_can_be_retried(error, reason):
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    with pytest.raises(LLMError) as caught:
        make_provider(handler).generate(REQUEST, timeout=5)
    assert caught.value.reason == reason
    assert caught.value.retryable


def test_slow_streams_stop_at_the_timeout():
    provider = make_provider(lambda request: reply())

    with pytest.raises(LLMError, match="timeout"):
        provider.generate(REQUEST, timeout=-1)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"status": "completed"}),
        httpx.Response(200, content=b"0" * (MAX_RESPONSE_BYTES + 1)),
        reply(status="incomplete"),
    ],
    ids=["not-json", "wrong-type", "no-steps", "too-large", "incomplete"],
)
def test_unusable_responses_are_rejected(response):
    with pytest.raises(LLMError, match="invalid_response"):
        make_provider(lambda request: response).generate(REQUEST, timeout=5)
