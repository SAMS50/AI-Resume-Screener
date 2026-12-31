import random
import time
from collections.abc import Callable
from dataclasses import dataclass

from rolefit.llm.provider import LLMError, LLMProvider, LLMRequest


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    attempt_timeout: float = 10
    total_timeout: float = 20
    base_delay: float = 0.5


def generate_with_retry(
    provider: LLMProvider,
    request: LLMRequest,
    policy: RetryPolicy,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """Retry transient failures while the total time allows it."""
    deadline = clock() + policy.total_timeout
    for attempt in range(1, policy.max_attempts + 1):
        try:
            return provider.generate(
                request, min(policy.attempt_timeout, deadline - clock())
            )
        except LLMError as error:
            delay = _backoff(attempt, error, policy)
            is_last = attempt == policy.max_attempts
            if is_last or not error.retryable or clock() + delay >= deadline:
                raise
        sleep(delay)
    raise AssertionError("unreachable")


def _backoff(attempt: int, error: LLMError, policy: RetryPolicy) -> float:
    delay = policy.base_delay * 2 ** (attempt - 1) * random.uniform(1, 1.5)
    return max(delay, error.retry_after or 0)
