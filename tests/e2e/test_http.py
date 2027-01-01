import pytest

from tests.pdf_files import make_image_only_pdf, make_pdf

RESUME = "Backend developer using Python and Postgres."
JOB = "Backend developer with Python, PostgreSQL and Docker."


def upload(content: bytes) -> dict:
    return {"resume_file": ("resume.pdf", content, "application/pdf")}


@pytest.mark.parametrize(
    "path",
    ["/", "/features", "/how-it-works", "/screen", "/about", "/docs", "/redoc"],
)
def test_pages_are_served(http, path):
    response = http.get(path)

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_text_and_pdf_give_the_same_result(http):
    from_text = http.post(
        "/api/analyze/evidence", data={"resume_text": RESUME, "job_description": JOB}
    )
    from_pdf = http.post(
        "/api/analyze/evidence",
        data={"job_description": JOB},
        files=upload(make_pdf(RESUME)),
    )

    assert from_text.status_code == from_pdf.status_code == 200
    assert from_text.json() == from_pdf.json()
    assert from_text.json()["matched_skills"] == ["Postgres", "Python"]
    assert from_text.json()["missing_skills"] == ["Docker"]


def test_job_without_known_skills_falls_back_to_text_similarity(http):
    response = http.post(
        "/api/analyze/evidence",
        data={"resume_text": RESUME, "job_description": "Florist for weddings."},
    )

    assert response.status_code == 200
    assert response.json()["scoring_mode"] == "text_similarity_only"


@pytest.mark.parametrize(
    ("fields", "content", "status"),
    [
        ({"resume_text": RESUME}, None, 422),
        ({"job_description": JOB}, None, 422),
        ({"job_description": JOB}, b"not a pdf", 415),
        ({"job_description": JOB}, make_image_only_pdf(), 422),
        ({"resume_text": RESUME, "job_description": JOB}, make_pdf(RESUME), 422),
        ({"resume_text": "a" * 50_001, "job_description": JOB}, None, 413),
    ],
    ids=["no-job", "no-resume", "not-pdf", "image-only", "both", "too-long"],
)
def test_invalid_requests_return_a_readable_error(http, fields, content, status):
    files = upload(content) if content is not None else None

    response = http.post("/api/analyze/evidence", data=fields, files=files)

    assert response.status_code == status
    assert isinstance(response.json()["detail"], str)


def test_evidence_is_quoted_from_an_uploaded_pdf(http):
    response = http.post(
        "/api/analyze/evidence",
        data={"job_description": JOB},
        files=upload(make_pdf(RESUME)),
    )

    assert response.status_code == 200
    assert [item["text"] for item in response.json()["evidence"]] == [RESUME]
