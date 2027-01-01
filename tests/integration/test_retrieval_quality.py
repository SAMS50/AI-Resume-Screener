"""Measures retrieval on fictional resumes whose relevant passages are labelled.

Settings were chosen on the first file only. The second was written afterwards.
"""

import json
import unicodedata
from collections.abc import Callable
from pathlib import Path

import pytest

from rolefit.rag.chunking import chunk_text
from rolefit.rag.retrieval import find_evidence
from rolefit.services.ai_analysis import find_private_evidence
from rolefit.services.parser import extract_pdf_text
from rolefit.services.skills import extract_skills
from tests.pdf_files import make_resume_pdf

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


def layout(case: dict) -> dict[str, list[str]]:
    return {
        "Professional Summary": ["Reliable colleague who enjoys careful, steady work."],
        "Work History": case["passages"][1:],
        "Education": ["Bachelor degree, Example University, 2017 - 2021."],
        "Interests": ["Cycling, cooking, photography and local history walks."],
    }


def as_text(case: dict) -> str:
    lines = [case["passages"][0]]
    for heading, items in layout(case).items():
        lines += [heading, *items]
    return "\n".join(lines)


def as_pdf(case: dict) -> str:
    return extract_pdf_text(make_resume_pdf(case["passages"][0], layout(case)))


def tidy(text: str) -> str:
    """Ignore line breaks and joined letters such as "\ufb01", which PDFs can contain."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def measure_layout(cases: list[dict], render: Callable) -> dict[str, float]:
    """Return averages for complete resumes.

    Purity is the share of retrieved words that belong to relevant passages. Sent is
    the share of the resume that the AI provider would receive.
    """
    totals = dict.fromkeys(("recall", "purity", "sections", "sent"), 0.0)
    for case in cases:
        resume = render(case)
        found = [tidy(item.text) for item in find_evidence(resume, case["job"])]
        relevant = [tidy(text) for text in relevant_passages(case)]
        hits = [text for text in relevant if any(text in item for item in found)]
        totals["recall"] += len(hits) / len(relevant)
        words = sum(len(item.split()) for item in found)
        totals["purity"] += (
            sum(len(hit.split()) for hit in hits) / words if words else 0
        )

        chunks = [(tidy(chunk.text), chunk.section) for chunk in chunk_text(resume)]
        labels = [
            section == heading.capitalize()
            for heading, items in layout(case).items()
            for item in items
            for text, section in chunks
            if tidy(item)[:40] in text
        ]
        totals["sections"] += sum(labels) / len(labels)
        sent = find_private_evidence(resume, case["job"])
        totals["sent"] += sum(len(item.text) for item in sent) / len(resume)
    return {name: total / len(cases) for name, total in totals.items()}


@pytest.mark.parametrize("render", [as_text, as_pdf])
@pytest.mark.parametrize(
    ("cases", "min_recall", "min_purity"),
    [(TUNING, 0.8, 0.6), (HELD_OUT, 0.9, 0.8)],
    ids=["tuning", "held-out"],
)
def test_complete_resumes_keep_their_structure(cases, min_recall, min_purity, render):
    result = measure_layout(cases, render)

    assert result["recall"] >= min_recall
    assert result["purity"] >= min_purity
    assert result["sections"] == 1
    assert result["sent"] <= 0.5
