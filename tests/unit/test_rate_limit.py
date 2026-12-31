from rolefit.core.rate_limit import SlidingWindowLimiter


class FakeClock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def test_blocks_after_the_limit_until_the_window_passes():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, clock=clock)

    assert limiter.hit("a") is None
    clock.now = 20
    assert limiter.hit("a") is None
    clock.now = 30
    assert limiter.hit("a") == 30
    clock.now = 60
    assert limiter.hit("a") is None


def test_keys_are_counted_separately():
    limiter = SlidingWindowLimiter(limit=1, clock=FakeClock())

    assert limiter.hit("a") is None
    assert limiter.hit("b") is None
    assert limiter.hit("a") is not None


def test_idle_keys_are_forgotten():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=1, clock=clock)
    limiter.hit("idle")

    clock.now = 61
    limiter.hit("active")

    assert set(limiter._hits) == {"active"}


def test_zero_limit_blocks_every_request():
    limiter = SlidingWindowLimiter(0)

    assert limiter.hit("client") == 60
    assert limiter.hit("client") == 60
