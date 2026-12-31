import pytest
from fastapi.testclient import TestClient

from rolefit.core.limits import MAX_PDF_BYTES, MAX_TEXT_LENGTH
from rolefit.main import app
from tests.pdf_files import make_image_only_pdf, make_pdf

RESUME = "Backend developer using Python and Postgres."
JOB = "Backend developer with Python, PostgreSQL and Docker."

client = TestClient(app)


def analyze(resume_pdf: bytes | None = None, **fields: str):
    files = None
    if resume_pdf is not None:
        files = {"resume_file": ("resume.pdf", resume_pdf, "application/pdf")}
    return client.post("/api/analyze", data=fields, files=files)


def test_health_reports_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyzes_pasted_resume():
    response = analyze(resume_text=RESUME, job_description=JOB)

    body = response.json()
    assert response.status_code == 200
    assert body["matched_skills"] == ["Postgres", "Python"]
    assert body["missing_skills"] == ["Docker"]
    assert body["skill_coverage"] == pytest.approx(2 / 3)
    assert body["scoring_mode"] == "hybrid"
    assert 50 < body["match_score"] < 100
    assert "gives no evidence of Docker" in body["summary"]
    assert body["summary_source"] == "rule_based"


def test_pdf_gives_same_result_as_pasted_text():
    from_pdf = analyze(make_pdf(RESUME), job_description=JOB)
    from_text = analyze(resume_text=RESUME, job_description=JOB)

    assert from_pdf.status_code == 200
    assert from_pdf.json() == from_text.json()


def test_job_without_skills_reports_fallback_mode():
    body = analyze(
        resume_text=RESUME, job_description="Florist for wedding bouquets."
    ).json()

    assert body["scoring_mode"] == "text_similarity_only"
    assert body["skill_coverage"] is None


@pytest.mark.parametrize(
    ("fields", "status", "message"),
    [
        ({"job_description": JOB}, 422, "resume does not contain"),
        ({"resume_text": "  \n", "job_description": JOB}, 422, "resume does not"),
        ({"resume_text": RESUME}, 422, "job description does not contain"),
        ({"resume_text": RESUME, "job_description": "123 !!"}, 422, "job description"),
        (
            {"resume_text": "a" * (MAX_TEXT_LENGTH + 1), "job_description": JOB},
            413,
            "longer than",
        ),
    ],
)
def test_rejects_unusable_text(fields, status, message):
    response = analyze(**fields)

    assert response.status_code == status
    assert message in response.json()["detail"]


@pytest.mark.parametrize(
    ("data", "status", "message"),
    [
        (b"just text", 415, "not a PDF"),
        (b"", 415, "not a PDF"),
        (b"%PDF-1.7 broken", 422, "damaged"),
        (make_image_only_pdf(), 422, "image-only"),
        (b"%PDF-" + b"0" * MAX_PDF_BYTES, 413, "5 MB"),
    ],
    ids=["not-pdf", "empty", "corrupt", "image-only", "too-large"],
)
def test_rejects_unusable_files(data, status, message):
    response = analyze(data, job_description=JOB)

    assert response.status_code == status
    assert message in response.json()["detail"]


def test_rejects_text_and_file_together():
    response = analyze(make_pdf(RESUME), resume_text=RESUME, job_description=JOB)

    assert response.status_code == 422
    assert "not both" in response.json()["detail"]


def test_malformed_field_keeps_the_default_fastapi_error():
    response = client.post(
        "/api/analyze", data={"resume_file": "text", "job_description": "Python"}
    )

    assert response.status_code == 422
    (issue,) = response.json()["detail"]
    assert issue["type"] == "value_error"
    assert issue["loc"] == ["body", "resume_file"]
