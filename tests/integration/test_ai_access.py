import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from tests.fake_llm import FakeProvider, make_output

URL = "/api/analyze/enhanced"
SAMPLE = {
    "resume_text": SAMPLE_RESUME,
    "job_description": SAMPLE_JOB,
    "ai_consent": "true",
}
OUTPUT = make_output(("The resume lists Python and FastAPI.", 0, "Python, FastAPI"))


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider(OUTPUT)


def test_signed_in_users_can_use_ai_from_anywhere(make_account_app, sign_in, provider):
    app = make_account_app(provider)
    user = sign_in(app, "asha@example.com")

    result = user.client.post(URL, data=SAMPLE, headers=user.csrf).json()
    page = user.client.get("/screen")

    assert result["analysis_source"] == "nlp_and_llm"
    assert user.csrf["X-CSRF-Token"] in page.text
    assert page.headers["cache-control"] == "no-store"


def test_visitors_are_asked_to_sign_in_even_locally(make_account_app, provider):
    client = TestClient(make_account_app(provider), client=("127.0.0.1", 1))

    result = client.post(URL, data=SAMPLE).json()

    assert result["fallback_reason"] == "sign_in_required"
    assert result["match_score"] == 52.5
    assert provider.requests == []
    assert 'id="ai-consent"' not in client.get("/screen").text


def test_other_sites_cannot_use_up_the_limit_of_a_user(
    make_account_app, sign_in, provider
):
    user = sign_in(make_account_app(provider), "asha@example.com")

    assert user.client.post(URL, data=SAMPLE).status_code == 403
    assert provider.requests == []


def test_daily_limit_is_shared_and_survives_a_restart(
    make_account_app, sign_in, provider
):
    first = sign_in(make_account_app(provider, ai_daily_limit=1), "asha@example.com")
    second = sign_in(make_account_app(provider, ai_daily_limit=1), "ravi@example.com")

    results = [
        person.client.post(URL, data=SAMPLE, headers=person.csrf).json()
        for person in (first, second)
    ]

    assert [item["fallback_reason"] for item in results] == [None, "daily_limit"]
    assert len(provider.requests) == 1


def test_no_call_is_made_when_usage_cannot_be_counted(
    make_account_app, sign_in, provider, monkeypatch
):
    user = sign_in(make_account_app(provider), "asha@example.com")
    monkeypatch.setattr("rolefit.dao.ai_usage.RESERVE", text("SELECT * FROM missing"))

    result = user.client.post(URL, data=SAMPLE, headers=user.csrf).json()

    assert result["fallback_reason"] == "unavailable"
    assert provider.requests == []


def test_screening_works_during_a_database_outage(
    make_account_app, sign_in, provider, monkeypatch
):
    def fail(*args):
        raise OperationalError("SELECT", {}, Exception("connection lost"))

    user = sign_in(make_account_app(provider), "asha@example.com")
    monkeypatch.setattr("rolefit.dao.users.UserDAO.get", fail)

    result = user.client.post(URL, data=SAMPLE, headers=user.csrf)
    account = user.client.get("/api/auth/me")

    assert user.client.get("/screen").status_code == 200
    assert result.json()["fallback_reason"] == "unavailable"
    assert account.status_code == 503
    assert "connection lost" not in account.text


def test_public_analysis_ignores_the_session(make_account_app, sign_in):
    user = sign_in(make_account_app(), "asha@example.com")

    for path in ("/api/analyze", "/api/analyze/evidence"):
        assert user.client.post(path, data=SAMPLE).status_code == 200
