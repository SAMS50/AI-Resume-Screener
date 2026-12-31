import pytest

from rolefit.llm.provider import LLMError, LLMRequest
from rolefit.llm.retry import RetryPolicy, generate_with_retry
from tests.fake_llm import FakeProvider

REQUEST = LLMRequest(instructions="", data="", response_schema={})
OUTAGE = LLMError("provider_error", retryable=True)


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.delays: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.delays.append(seconds)
        self.now += seconds


def run(provider: FakeProvider, time: FakeTime) -> str:
    return generate_with_retry(
        provider, REQUEST, RetryPolicy(), sleep=time.sleep, clock=time.clock
    )


def test_transient_failures_are_retried_with_growing_delays():
    time = FakeTime()

    assert run(FakeProvider(OUTAGE, OUTAGE, "ok"), time) == "ok"
    assert 0.5 <= time.delays[0] <= 0.75
    assert 1 <= time.delays[1] <= 1.5


def test_retries_are_limited():
    provider = FakeProvider(OUTAGE)

    with pytest.raises(LLMError):
        run(provider, FakeTime())
    assert len(provider.requests) == 3


def test_permanent_failures_are_not_retried():
    provider = FakeProvider(LLMError("provider_error"))

    with pytest.raises(LLMError):
        run(provider, FakeTime())
    assert len(provider.requests) == 1


def test_waits_as_long_as_the_provider_asks():
    time = FakeTime()
    busy = LLMError("rate_limited", retryable=True, retry_after=5)

    assert run(FakeProvider(busy, "ok"), time) == "ok"
    assert time.delays == [5]


def test_gives_up_when_the_wait_exceeds_the_total_time():
    time = FakeTime()
    busy = LLMError("rate_limited", retryable=True, retry_after=60)
    provider = FakeProvider(busy, "ok")

    with pytest.raises(LLMError, match="rate_limited"):
        run(provider, time)
    assert time.delays == []


def test_attempts_get_only_the_time_that_is_left():
    time = FakeTime()
    timeouts = []

    class SlowProvider(FakeProvider):
        def generate(self, request, timeout):
            timeouts.append(timeout)
            time.now += timeout
            raise LLMError("timeout", retryable=True)

    with pytest.raises(LLMError, match="timeout"):
        run(SlowProvider(), time)
    assert timeouts[0] == 10
    assert timeouts[1] < 10
    assert time.now <= 20
