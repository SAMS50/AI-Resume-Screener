import json
import logging

import pytest
from fastapi.testclient import TestClient

from rolefit.core.logging import JsonFormatter
from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.provider import LLMError
from rolefit.main import create_app
from tests.fake_llm import FakeProvider, make_output
from tests.pdf_files import make_pdf

URL = "/api/analyze/enhanced"
# The sample matches FastAPI, Git, Postgres, Python and REST API. It does not match
# AWS, CI/CD and Docker.
SAMPLE = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}
STRENGTH = (["Python", "FastAPI"], "Python and FastAPI suit web services.")
SUGGESTION = (["Docker"], "Package your FastAPI service with Docker.")
GOOD_OUTPUT = make_output(strengths=(STRENGTH,), suggestions=(SUGGESTION,))


def make_client(provider: FakeProvider | None, **settings) -> TestClient:
    app = create_app(Settings(_env_file=None, **settings), llm_provider=provider)
    return TestClient(app)


def analyze(client: TestClient, **fields) -> dict:
    response = client.post(URL, data=SAMPLE | {"ai_consent": "true"} | fields)
    assert response.status_code == 200
    return response.json()


def test_feedback_is_added_to_the_unchanged_nlp_result():
    client = make_client(FakeProvider(GOOD_OUTPUT))

    result = analyze(client)
    plain = client.post("/api/analyze/evidence", data=SAMPLE).json()

    assert {name: result[name] for name in plain} == plain
    assert result["analysis_source"] == "nlp_and_llm"
    assert result["fallback_reason"] is None
    assert result["ai_analysis"] == {
        "provider": "Fake AI",
        "model": "fake-1",
        "overview": "Your resume covers part of what the job asks for.",
        "strengths": [{"skills": STRENGTH[0], "comment": STRENGTH[1]}],
        "suggestions": [{"skills": SUGGESTION[0], "comment": SUGGESTION[1]}],
    }


@pytest.mark.parametrize("as_pdf", [False, True], ids=["text", "pdf"])
def test_no_submitted_text_reaches_the_provider(as_pdf):
    resume = "Asha Example, asha@example.com. Built Python tools at Zyxcorp."
    fields = {
        "job_description": "Initech hires for its secret Falcon project: Python, Docker",
        "ai_consent": "true",
    }
    files = None
    if as_pdf:
        files = {"resume_file": ("Asha-Example.pdf", make_pdf(resume))}
    else:
        fields["resume_text"] = resume
    provider = FakeProvider(GOOD_OUTPUT)

    response = make_client(provider).post(URL, data=fields, files=files)

    assert response.json()["matched_skills"] == ["Python"]
    (request,) = provider.requests
    sent = (request.data + request.instructions).lower()
    for detail in ("asha", "@", "zyxcorp", "initech", "falcon", "secret", "tools"):
        assert detail not in sent


@pytest.mark.parametrize(
    "rejected",
    [
        make_output(strengths=(STRENGTH, (["Docker"], "You know how to use it."))),
        make_output(strengths=(STRENGTH, (["Python"], "You could add Kubernetes."))),
        make_output(strengths=(STRENGTH, (["Python"], "You have years of practice."))),
        make_output(strengths=(STRENGTH, (["Python"], "They should hire you now."))),
        make_output(
            strengths=(STRENGTH,), suggestions=((["Python"], "Learn the basics."),)
        ),
    ],
    ids=["missing-skill", "unlisted-skill", "years", "verdict", "matched-skill"],
)
def test_unsupported_comments_are_removed_one_by_one(rejected):
    analysis = analyze(make_client(FakeProvider(rejected)))["ai_analysis"]

    assert [item["comment"] for item in analysis["strengths"]] == [STRENGTH[1]]
    assert analysis["suggestions"] == []


def test_ordinary_words_are_not_taken_for_skills():
    comment = "Python is often used for data analysis and statistics."
    output = make_output(strengths=((["Python"], comment),))

    analysis = analyze(make_client(FakeProvider(output)))["ai_analysis"]

    assert analysis["strengths"][0]["comment"] == comment


@pytest.mark.parametrize(
    ("output", "reason"),
    [
        (LLMError("rate_limited"), "rate_limited"),
        (LLMError("timeout"), "timeout"),
        (LLMError("provider_error"), "provider_error"),
        ("I think this candidate is great!", "invalid_response"),
        ('{"strengths": []}', "invalid_response"),
        (GOOD_OUTPUT[:-1] + ', "score": 99}', "invalid_response"),
        (make_output(), "unsupported"),
        (make_output("You are a Kubernetes expert.", (STRENGTH,)), "unsupported"),
    ],
)
def test_failures_fall_back_to_the_nlp_result(output, reason):
    client = make_client(FakeProvider(output))

    result = analyze(client)

    assert result["analysis_source"] == "nlp"
    assert result["ai_analysis"] is None
    assert result["fallback_reason"] == reason
    plain = client.post("/api/analyze", data=SAMPLE).json()
    assert {name: result[name] for name in plain} == plain


@pytest.mark.parametrize("fields", [{}, {"ai_consent": "false"}])
def test_nothing_is_sent_without_consent(fields):
    provider = FakeProvider(GOOD_OUTPUT)

    response = make_client(provider).post(URL, data=SAMPLE | fields)

    assert response.status_code == 422
    assert provider.requests == []


@pytest.mark.parametrize("path", ["/api/analyze", "/api/analyze/evidence"])
def test_standard_endpoints_never_call_the_provider(path):
    provider = FakeProvider(GOOD_OUTPUT)

    make_client(provider).post(path, data=SAMPLE | {"ai_consent": "true"})

    assert provider.requests == []


def test_job_without_known_skills_uses_no_analysis():
    provider = FakeProvider(GOOD_OUTPUT)

    result = analyze(make_client(provider), job_description="Head chef wanted.")

    assert result["fallback_reason"] == "no_skills"
    assert provider.requests == []


def test_daily_limit_stops_further_calls():
    provider = FakeProvider(GOOD_OUTPUT)
    client = make_client(provider, ai_daily_limit=2)

    reasons = [analyze(client)["fallback_reason"] for _ in range(3)]

    assert reasons == [None, None, "daily_limit"]
    assert len(provider.requests) == 2


def test_missing_key_falls_back_and_hides_the_option():
    client = make_client(None, ai_analysis_enabled=True)

    assert analyze(client)["fallback_reason"] == "unavailable"
    assert 'id="ai-consent"' not in client.get("/screen").text


def test_workspace_names_the_provider_and_leaves_consent_unchecked():
    page = make_client(FakeProvider(GOOD_OUTPUT)).get("/screen").text

    assert '<input type="checkbox" id="ai-consent">' in page
    assert "Fake AI receives only the skill names" in page


def test_a_configured_key_creates_the_gemini_provider():
    settings = Settings(
        _env_file=None, ai_analysis_enabled=True, gemini_api_key="test-key-value"
    )

    assert create_app(settings).state.ai_analyzer.provider.name == "Google Gemini"


def test_logs_hold_the_outcome_but_no_content(caplog):
    with caplog.at_level(logging.INFO, logger="rolefit"):
        analyze(make_client(FakeProvider(LLMError("timeout"))))

    lines = [JsonFormatter().format(record) for record in caplog.records]
    entry = next(json.loads(line) for line in lines if "ai analysis" in line)
    assert entry["outcome"] == "timeout"
    assert "Asha" not in "".join(lines)
    assert "FastAPI" not in "".join(lines)
