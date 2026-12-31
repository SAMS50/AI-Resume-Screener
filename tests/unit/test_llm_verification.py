import pytest

from rolefit.llm.schemas import StrengthDraft
from rolefit.llm.verification import is_supported, is_unmet_requirement

PROJECT = (
    "Library Tracker: built a RESTful API with FastAPI and PostgreSQL for managing "
    "book loans, with unit tests in Pytest."
)
API_QUOTE = "built a RESTful API with FastAPI and PostgreSQL"
JOB = "Python developer. Experience with Docker is a plus. Manage vendor contracts."


def check(claim: str, quote: str, passage: str = PROJECT) -> bool:
    return is_supported(StrengthDraft(claim=claim, passage_id=0, quote=quote), passage)


@pytest.mark.parametrize(
    ("claim", "quote", "passage"),
    [
        (
            "The resume describes building a REST API with FastAPI and Postgres.",
            API_QUOTE,
            PROJECT,
        ),
        ("The resume lists Go and SQL.", "Go, SQL", "Skills: Go,\nSQL"),
        (
            "The resume states an interest in learning Docker.",
            "Interested in learning Docker",
            "Interested in learning Docker.",
        ),
        (
            "The resume describes managed budgets.",
            "managing budgets",
            "managing budgets",
        ),
    ],
    ids=["aliases", "case-sensitive-skill", "hedge-kept", "inflection"],
)
def test_accepts_claims_that_restate_the_quote(claim, quote, passage):
    assert check(claim, quote, passage)


@pytest.mark.parametrize(
    "quote",
    ["built a GraphQL API", "Built a RESTful API", "STful API with Fast", "with a and"],
    ids=["invented", "altered-case", "partial-words", "rearranged"],
)
def test_rejects_quotes_that_are_not_in_the_passage(quote):
    assert not check("The resume describes an API.", quote)


@pytest.mark.parametrize(
    "claim",
    [
        "The resume describes building a REST API with Django.",
        "The resume shows an expert building REST APIs with FastAPI.",
        "The resume describes 5 years of building a REST API.",
        "The resume describes building a REST API for hospitals.",
        "The resume describes certified experience with FastAPI.",
    ],
    ids=["skill", "seniority", "number", "industry", "qualification"],
)
def test_rejects_facts_missing_from_a_genuine_quote(claim):
    assert not check(claim, API_QUOTE)


@pytest.mark.parametrize(
    "passage",
    [
        "I have no experience\nwith Docker. Python too.",
        "Currently learning to deploy with Docker.",
        "Never worked with Docker.",
    ],
)
def test_rejects_quotes_that_leave_out_a_negation_or_hedge(passage):
    assert not check("The resume lists Docker.", "with Docker", passage)


def test_rejects_hiring_verdicts_even_when_quoted():
    passage = "An ideal and exceptional hire with Python."

    assert not check("The resume shows an ideal Python hire.", passage, passage)


def test_rejects_quotes_with_removed_details():
    passage = "Python lead at [removed]"

    assert not check("The resume lists Python lead at removed.", passage, passage)


def test_reversed_roles_are_a_known_gap():
    passage = "Reported to the manager who led the Python team."

    assert check(
        "The resume describes leading the Python team.", "led the Python team", passage
    )


@pytest.mark.parametrize(
    ("requirement", "expected"),
    [
        ("Experience with Docker is a plus", True),
        ("Manage vendor contracts", True),
        ("Python developer", False),
        ("Kubernetes", False),
        ("is a", False),
    ],
    ids=["optional", "no-known-skill", "in-resume", "not-in-job", "no-content"],
)
def test_unmet_requirements_must_be_in_the_job_and_not_in_the_resume(
    requirement, expected
):
    assert is_unmet_requirement(requirement, JOB, "Python and SQL") is expected


def test_requirement_worded_like_the_resume_is_not_unmet():
    assert not is_unmet_requirement(
        "Manage vendor contracts", JOB, "Managed contracts for every vendor."
    )
