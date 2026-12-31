import json
import time

import httpx
from pydantic import SecretStr

from rolefit.llm.provider import LLMError, LLMRequest

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
MAX_OUTPUT_TOKENS = 2048
MAX_RESPONSE_BYTES = 256 * 1024


class GeminiProvider:
    name = "Google Gemini"

    def __init__(
        self,
        api_key: SecretStr,
        model: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = model
        self._client = httpx.Client(
            headers={
                "x-goog-api-key": api_key.get_secret_value(),
                "Api-Revision": API_REVISION,
            },
            transport=transport,
        )

    def generate(self, request: LLMRequest, timeout: float) -> str:
        body = {
            "model": self.model,
            # Google otherwise keeps the request and response for up to 55 days.
            "store": False,
            "system_instruction": request.instructions,
            "input": request.data,
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": request.response_schema,
            },
        }
        try:
            status, headers, content = self._post(body, timeout)
        except httpx.TimeoutException:
            raise LLMError("timeout", retryable=True) from None
        except httpx.HTTPError:
            raise LLMError("provider_error", retryable=True) from None
        if status != 200:
            raise _error_for_status(status, headers)
        return _read_output_text(content)

    def _post(self, body: dict, timeout: float) -> tuple[int, httpx.Headers, bytes]:
        # HTTPX timeouts apply to each read, so the total time is checked as well.
        deadline = time.monotonic() + timeout
        content = bytearray()
        with self._client.stream("POST", URL, json=body, timeout=timeout) as response:
            for chunk in response.iter_bytes():
                content += chunk
                if time.monotonic() > deadline:
                    raise LLMError("timeout", retryable=True)
                if len(content) > MAX_RESPONSE_BYTES:
                    raise LLMError("invalid_response")
            return response.status_code, response.headers, bytes(content)


def _error_for_status(status: int, headers: httpx.Headers) -> LLMError:
    if status == 429:
        seconds = headers.get("retry-after", "")
        return LLMError(
            "rate_limited",
            retryable=True,
            retry_after=float(seconds) if seconds.isdecimal() else None,
        )
    return LLMError("provider_error", retryable=status == 408 or status >= 500)


def _read_output_text(content: bytes) -> str:
    try:
        interaction = json.loads(content)
        if interaction["status"] != "completed":
            raise LLMError("invalid_response")
        return "".join(
            part["text"]
            for step in interaction["steps"]
            if step["type"] == "model_output"
            for part in step["content"]
            if part["type"] == "text"
        )
    except (ValueError, KeyError, TypeError):
        raise LLMError("invalid_response") from None
