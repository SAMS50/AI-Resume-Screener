from dataclasses import dataclass
from typing import Literal, Protocol

FailureReason = Literal["rate_limited", "timeout", "provider_error", "invalid_response"]


@dataclass(frozen=True)
class LLMRequest:
    instructions: str
    data: str
    response_schema: dict


class LLMError(Exception):
    """A failed call. Holds no request or response content."""

    def __init__(
        self,
        reason: FailureReason,
        *,
        retryable: bool = False,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.retryable = retryable
        self.retry_after = retry_after


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, request: LLMRequest, timeout: float) -> str:
        """Return the model's JSON text, or raise LLMError."""
