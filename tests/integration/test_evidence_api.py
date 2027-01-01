from dataclasses import asdict

from fastapi.testclient import TestClient

from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.main import app
from rolefit.services.scoring import screen_resume
from rolefit.services.summarizer import summarize
from tests.pdf_files import make_pdf

client = TestClient(app)
SAMPLE = {"resume_text": SAMPLE_RESUME, "job_description": SAMPLE_JOB}


def test_adds_evidence_without_changing_the_screening_result():
    response = client.post("/api/analyze/evidence", data=SAMPLE).json()

    evidence = response.pop("evidence")
    result = screen_resume(SAMPLE_RESUME, SAMPLE_JOB)
    assert response == asdict(result) | {
        "summary": summarize(result),
        "summary_source": "rule_based",
    }
    assert 1 <= len(evidence) <= 3
    assert all(item["text"] in SAMPLE_RESUME for item in evidence)
    assert any("Library Tracker" in item["text"] for item in evidence)
    assert set(evidence[0]) == {"text", "relevance", "matched_skills"}


def test_quotes_an_uploaded_pdf():
    response = client.post(
        "/api/analyze/evidence",
        data={"job_description": "Python developer"},
        files={"resume_file": ("resume.pdf", make_pdf("Wrote Python services."))},
    )

    (item,) = response.json()["evidence"]
    assert item["text"] == "Wrote Python services."
    assert item["matched_skills"] == ["Python"]


def test_unrelated_resume_has_no_evidence():
    data = {"resume_text": "Head chef.", "job_description": "Python developer"}

    assert client.post("/api/analyze/evidence", data=data).json()["evidence"] == []


def test_invalid_input_is_rejected_like_in_the_enhanced_analysis():
    data = {"job_description": "Python developer"}

    standard = client.post("/api/analyze/evidence", data=data)
    enhanced = client.post("/api/analyze/enhanced", data=data | {"ai_consent": "true"})

    assert standard.status_code == enhanced.status_code == 422
    assert standard.json() == enhanced.json()
