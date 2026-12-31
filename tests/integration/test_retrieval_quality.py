"""Measures retrieval on fictional resumes whose relevant passages are labelled.

Settings were chosen on the first file only. The second was written afterwards.
"""

import json
from pathlib import Path

import pytest

from rolefit.rag.retrieval import find_evidence
from rolefit.services.skills import extract_skills

DATA_DIR = Path(__file__).parents[1] / "data"


def load(name: str) -> list[dict]:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


TUNING = load("retrieval_cases.json")
HELD_OUT = load("retrieval_cases_held_out.json")


def relevant_passages(case: dict) -> list[str]:
    return [case["passages"][index] for index in case["relevant"]]


def measure(cases: list[dict]) -> tuple[float, float]:
    """Return the average recall and precision of the top three passages."""
    recalls, precisions = [], []
    for case in cases:
        relevant = relevant_passages(case)
        found = find_evidence("\n\n".join(case["passages"]), case["job"])
        hits = [text for text in relevant if any(text in item.text for item in found)]
        recalls.append(len(hits) / len(relevant))
        precisions.append(len(hits) / len(found) if found else 0)
    return sum(recalls) / len(cases), sum(precisions) / len(cases)


@pytest.mark.parametrize(
    ("cases", "min_recall", "min_precision"),
    [(TUNING, 0.85, 0.7), (HELD_OUT, 0.9, 0.9)],
    ids=["tuning", "held-out"],
)
def test_relevant_passages_are_found(cases, min_recall, min_precision):
    recall, precision = measure(cases)

    assert recall >= min_recall
    assert precision >= min_precision


@pytest.mark.parametrize("case", TUNING + HELD_OUT, ids=lambda case: case["name"])
def test_evidence_is_grounded_in_the_resume(case):
    resume = "\n\n".join(case["passages"])

    for item in find_evidence(resume, case["job"]):
        assert item.text in resume
        assert set(item.matched_skills) <= extract_skills(item.text)
        assert set(item.matched_skills) <= extract_skills(case["job"])


def test_different_wording_is_a_known_gap():
    case = next(case for case in TUNING if case["name"] == "different wording")
    found = {
        item.text for item in find_evidence("\n\n".join(case["passages"]), case["job"])
    }

    assert not found & set(relevant_passages(case))
