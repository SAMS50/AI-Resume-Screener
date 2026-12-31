import json

import pytest
from fastapi.testclient import TestClient

from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.provider import LLMError
from rolefit.main import app, create_app
from tests.fake_llm import FakeProvider, make_output

URL = "/api/analyze/sample"
CONFIRMED = {"is_eligible": "true"}
OUTPUT = make_output(("The resume lists Python and FastAPI.", 0, "Python, FastAPI"))


def make_visitor(provider: FakeProvider, **settings) -> TestClient:
    sample_app = create_app(Settings(_env_file=None, **settings), provider)
    return TestClient(sample_app, client=("203.0.113.5", 1))


def test_visitors_can_run_the_sample_without_billing():
    visitor = make_visitor(FakeProvider(OUTPUT))

    result = visitor.post(URL, data=CONFIRMED).json()
    fields = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}
    plain = visitor.post("/api/analyze/evidence", data=fields).json()

    assert result["analysis_source"] == "nlp_and_llm"
    assert {name: result[name] for name in plain} == plain


def test_submitted_text_cannot_reach_the_provider_through_the_sample():
    provider = FakeProvider(OUTPUT)
    private = {"resume_text": "Private words", "job_description": "Private words"}

    make_visitor(provider).post(URL, data=CONFIRMED | private)

    (request,) = provider.requests
    assert "Private words" not in request.data
    assert json.loads(request.data)


@pytest.mark.parametrize("fields", [{}, {"is_eligible": "false"}])
def test_sample_needs_the_confirmation_google_requires(fields):
    provider = FakeProvider(OUTPUT)

    assert make_visitor(provider).post(URL, data=fields).status_code == 422
    assert provider.requests == []


def test_provider_limits_fall_back_to_the_nlp_result():
    visitor = make_visitor(FakeProvider(LLMError("rate_limited")))

    result = visitor.post(URL, data=CONFIRMED).json()

    assert result["fallback_reason"] == "rate_limited"
    assert result["match_score"] == 52.5


def test_daily_limit_covers_the_sample():
    provider = FakeProvider(OUTPUT)
    visitor = make_visitor(provider, ai_daily_limit=1)

    reasons = [
        visitor.post(URL, data=CONFIRMED).json()["fallback_reason"] for _ in range(2)
    ]

    assert reasons == [None, "daily_limit"]
    assert len(provider.requests) == 1


def test_workspace_offers_the_sample_only_when_ai_is_configured():
    configured = make_visitor(FakeProvider(OUTPUT)).get("/screen").text

    assert 'id="ai-sample-button"' in configured
    assert 'id="ai-consent"' not in configured
    assert 'id="ai-sample-button"' not in TestClient(app).get("/screen").text
