from datetime import date

from rolefit.llm.usage import InMemoryDailyUsage


def test_limit_applies_per_day():
    day = date(2027, 1, 1)
    usage = InMemoryDailyUsage(limit=2, today=lambda: day)

    assert [usage.reserve() for _ in range(3)] == [True, True, False]
    day = date(2027, 1, 2)
    assert usage.reserve()


def test_zero_blocks_every_analysis():
    assert not InMemoryDailyUsage(limit=0).reserve()
