from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from tests.e2e.ai_app import OUTAGE_WORD

SAMPLE = {
    "resume_text": SAMPLE_RESUME,
    "job_description": SAMPLE_JOB,
    "ai_consent": "true",
}


def test_ai_feedback_is_checked_before_it_is_returned(ai_http):
    result = ai_http.post("/api/analyze/enhanced", data=SAMPLE).json()

    assert result["analysis_source"] == "nlp_and_llm"
    assert len(result["ai_analysis"]["strengths"]) == 1
    assert result["ai_analysis"]["gaps"][0]["requirement"] == "Docker"
    assert result["match_score"] == 52.5


def test_provider_outage_still_returns_the_nlp_result(ai_http):
    job = f"{SAMPLE_JOB} {OUTAGE_WORD}"

    response = ai_http.post(
        "/api/analyze/enhanced", data=SAMPLE | {"job_description": job}
    )

    assert response.status_code == 200
    assert response.json()["fallback_reason"] == "provider_error"
    assert response.json()["summary_source"] == "rule_based"


def test_ai_is_off_by_default(http):
    result = http.post("/api/analyze/enhanced", data=SAMPLE).json()

    assert result["analysis_source"] == "nlp"
    assert result["fallback_reason"] == "unavailable"
