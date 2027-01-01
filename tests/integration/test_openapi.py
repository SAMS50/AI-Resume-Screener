import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rolefit.core.settings import Settings
from rolefit.main import app, create_app
from rolefit.schemas.screening import (
    AI_ANALYSIS_EXAMPLE,
    EVIDENCE_EXAMPLE,
    SCREENING_EXAMPLE,
)
from tests.fake_llm import FakeProvider

SPEC_PATH = Path(__file__).parents[2] / "docs" / "openapi.json"
REQUEST_SCHEMA = "Body_analyze_with_evidence_api_analyze_evidence_post"
client = TestClient(app)


def test_exported_spec_matches_the_application():
    exported = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    assert exported == app.openapi(), "Run: python scripts/export_openapi.py"


def test_documented_request_gives_the_documented_responses():
    schema = app.openapi()["components"]["schemas"][REQUEST_SCHEMA]
    fields = schema["properties"]
    request = {
        name: fields[name]["examples"][0] for name in ("resume_text", "job_description")
    }

    response = client.post("/api/analyze/evidence", data=request).json()

    for name in ("skill_coverage", "text_similarity"):
        response[name] = round(response[name], 3)
    (passage,) = response.pop("evidence")
    passage["relevance"] = round(passage["relevance"], 3)
    assert response == SCREENING_EXAMPLE
    assert passage == EVIDENCE_EXAMPLE


@pytest.mark.parametrize("path", ["/api/analyze/evidence", "/api/analyze/enhanced"])
def test_malformed_fields_are_named_without_echoing_their_value(path):
    response = client.post(
        path,
        data={"resume_file": "asha@example.com", "job_description": "Python"},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid value for: resume_file."}


def test_documented_ai_feedback_would_pass_the_checks():
    schema = app.openapi()["components"]["schemas"][REQUEST_SCHEMA]
    fields = {
        name: schema["properties"][name]["examples"][0]
        for name in ("resume_text", "job_description")
    }
    examples = AI_ANALYSIS_EXAMPLE
    strengths = [item | {"passage_id": 0} for item in examples["strengths"]]
    written = {name: examples[name] for name in ("overview", "gaps")}
    output = json.dumps(written | {"strengths": strengths})
    ai_client = TestClient(create_app(Settings(_env_file=None), FakeProvider(output)))

    response = ai_client.post(
        "/api/analyze/enhanced", data=fields | {"ai_consent": "true"}
    )

    analysis = response.json()["ai_analysis"]
    assert {name: analysis[name] for name in written} == written
    assert analysis["strengths"] == examples["strengths"]
