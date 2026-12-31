import json

import pytest
from fastapi.testclient import TestClient

from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.recorded import ANSWER_PATH
from rolefit.main import app, create_app
from tests.fake_llm import FakeProvider, make_output

client = TestClient(app)


def test_every_recorded_finding_passes_the_current_checks():
    recorded = json.loads(ANSWER_PATH.read_text(encoding="utf-8"))

    analysis = client.get("/api/analyze/sample").json()["ai_analysis"]

    assert analysis["strengths"] == [
        {name: item[name] for name in ("claim", "quote", "job_need")}
        for item in recorded["strengths"]
    ]
    assert analysis["unmet_requirements"] == recorded["unmet_requirements"]


def test_sample_has_the_same_nlp_result_as_a_normal_request():
    sample = client.get("/api/analyze/sample").json()
    fields = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}
    result = client.post("/api/analyze/evidence", data=fields).json()

    assert {name: sample[name] for name in result} == result
    assert sample["recorded_on"] == "2026-12-31"


def test_sample_never_calls_the_provider(monkeypatch):
    def fail(*args):
        pytest.fail("The provider was called.")

    monkeypatch.setattr(GeminiProvider, "generate", fail)

    assert client.get("/api/analyze/sample").status_code == 200


def test_unconfirmed_billing_offers_the_sample_instead_of_consent():
    settings = Settings(
        _env_file=None,
        ai_analysis_enabled=True,
        gemini_api_key="test-key-value",
        database_url="sqlite://",
    )

    page = TestClient(create_app(settings)).get("/screen").text

    assert 'id="ai-sample-button"' in page
    assert 'id="ai-consent"' not in page


def test_live_analysis_replaces_the_sample():
    live = create_app(Settings(_env_file=None), FakeProvider(make_output()))

    page = TestClient(live, client=("127.0.0.1", 1)).get("/screen").text

    assert 'id="ai-consent"' in page
    assert 'id="ai-sample-button"' not in page
