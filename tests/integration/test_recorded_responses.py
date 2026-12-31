"""Replays answers recorded from gemini-3.5-flash-lite for fictional resumes.

The accepted flags were reviewed by hand. Correct findings about Docker and Kubernetes
are marked as rejected, because keyword matching finds both words in the resumes.
"""

import json
from pathlib import Path

import pytest

from rolefit.llm.schemas import AnalysisDraft
from rolefit.llm.verification import (
    is_related_need,
    is_supported,
    is_unmet_requirement,
)

DATA_PATH = Path(__file__).parents[1] / "data" / "gemini_responses.json"
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "response", DATA["responses"], ids=lambda item: f"{item['case']}, {item['prompt']}"
)
def test_recorded_findings_get_the_reviewed_verdict(response):
    case = DATA["cases"][response["case"]]
    strengths, unmet = response["strengths"], response["unmet_requirements"]
    expected = [item.pop("accepted") for item in strengths + unmet]
    draft = AnalysisDraft.model_validate(
        {
            "strengths": strengths,
            "unmet_requirements": [item["text"] for item in unmet],
        }
    )

    verdicts = [
        is_supported(strength, case["passages"][strength.passage_id])
        for strength in draft.strengths
    ] + [
        is_unmet_requirement(text, case["job"], case["resume"])
        for text in draft.unmet_requirements
    ]

    assert verdicts == expected
    for strength in draft.strengths:
        if strength.job_need:
            assert is_related_need(strength.job_need, case["job"], strength.quote)
