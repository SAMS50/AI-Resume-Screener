import json
from pathlib import Path

from fastapi.testclient import TestClient

from rolefit.main import app
from rolefit.schemas.screening import SCREENING_EXAMPLE

SPEC_PATH = Path(__file__).parents[2] / "docs" / "openapi.json"
client = TestClient(app)


def test_exported_spec_matches_the_application():
    exported = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    assert exported == app.openapi(), "Run: python scripts/export_openapi.py"


def test_documented_request_gives_the_documented_response():
    schema = app.openapi()["components"]["schemas"]["Body_analyze_api_analyze_post"]
    fields = schema["properties"]
    request = {
        name: fields[name]["examples"][0] for name in ("resume_text", "job_description")
    }

    response = client.post("/api/analyze", data=request).json()

    for name in ("skill_coverage", "text_similarity"):
        response[name] = round(response[name], 3)
    assert response == SCREENING_EXAMPLE


def test_malformed_fields_are_named_without_echoing_their_value():
    response = client.post(
        "/api/analyze",
        data={"resume_file": "asha@example.com", "job_description": "Python"},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid value for: resume_file."}
