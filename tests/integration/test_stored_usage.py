import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from rolefit.core.database import create_database_engine
from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.stored_usage import DatabaseDailyUsage
from rolefit.main import create_app
from tests.fake_llm import FakeProvider, make_output

SAMPLE = {
    "resume_text": SAMPLE_RESUME,
    "job_description": SAMPLE_JOB,
    "ai_consent": "true",
}
OUTPUT = make_output(("The resume lists Python and FastAPI.", 0, "Python, FastAPI"))


@pytest.fixture
def database_url(tmp_path):
    """TEST_DATABASE_URL in CI, otherwise a temporary SQLite file."""
    url = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'usage.db'}")
    yield url
    engine = create_database_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS daily_ai_usage"))
    engine.dispose()


@pytest.fixture
def engine(database_url):
    engine = create_database_engine(database_url)
    yield engine
    engine.dispose()


def make_visitor(provider, address="203.0.113.5", **settings) -> TestClient:
    app = create_app(Settings(_env_file=None, **settings), provider)
    return TestClient(app, client=(address, 1))


def fallback_reason(client: TestClient, **request) -> str | None:
    response = client.post("/api/analyze/enhanced", data=SAMPLE, **request)
    assert response.status_code == 200
    assert response.json()["match_score"] == 52.5
    return response.json()["fallback_reason"]


def test_limit_holds_for_parallel_requests(engine):
    usage = DatabaseDailyUsage(engine, limit=5)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: usage.reserve(), range(20)))

    assert results.count(True) == 5


def test_limit_survives_a_restart_and_resets_the_next_day(engine):
    day = date(2027, 1, 1)
    first = DatabaseDailyUsage(engine, limit=1, today=lambda: day)
    restarted = DatabaseDailyUsage(engine, limit=1, today=lambda: day)

    assert first.reserve()
    assert not restarted.reserve()
    day = date(2027, 1, 2)
    assert restarted.reserve()


def test_zero_limit_blocks_every_analysis(engine):
    assert not DatabaseDailyUsage(engine, limit=0).reserve()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_hosted_database_urls_use_the_installed_driver(scheme):
    engine = create_database_engine(f"{scheme}://user:secret@db.example.com/app")

    assert engine.url.drivername == "postgresql+psycopg"
    assert "secret" not in repr(engine)


def test_visitors_can_use_ai_once_usage_is_stored(database_url):
    provider = FakeProvider(OUTPUT)
    visitor = make_visitor(provider, database_url=database_url)

    assert fallback_reason(visitor) is None
    assert 'id="ai-consent"' in visitor.get("/screen").text


def test_daily_limit_is_kept_across_deployments(database_url):
    provider = FakeProvider(OUTPUT)
    settings = {"database_url": database_url, "ai_daily_limit": 1}

    before = fallback_reason(make_visitor(provider, **settings))
    after = fallback_reason(make_visitor(provider, **settings))

    assert (before, after) == (None, "daily_limit")
    assert len(provider.requests) == 1


def test_one_visitor_cannot_use_up_the_shared_limit(database_url):
    visitor = make_visitor(
        FakeProvider(OUTPUT),
        database_url=database_url,
        ai_daily_limit_per_client=2,
        trusted_proxy_hops=1,
    )
    addresses = ["203.0.113.1"] * 3 + ["203.0.113.2"]

    reasons = [
        fallback_reason(visitor, headers={"X-Forwarded-For": address})
        for address in addresses
    ]

    assert reasons == [None, None, "client_limit", None]


def test_no_call_is_made_when_the_database_is_down(tmp_path):
    provider = FakeProvider(OUTPUT)
    missing = tmp_path / "missing" / "usage.db"
    visitor = make_visitor(provider, database_url=f"sqlite:///{missing}")

    assert fallback_reason(visitor) == "unavailable"
    assert provider.requests == []
    assert visitor.get("/health").status_code == 200
