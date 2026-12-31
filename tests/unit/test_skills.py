import pytest

from rolefit.services.skills import extract_skills


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("JS", "JavaScript"),
        ("TS", "TypeScript"),
        ("PostgreSQL", "Postgres"),
        ("RESTful API", "REST API"),
        ("REST APIs", "REST API"),
        ("ML", "Machine Learning"),
        ("NLP", "Natural Language Processing"),
        ("K8s", "Kubernetes"),
        ("golang", "Go"),
        ("sklearn", "Scikit-learn"),
        ("ASP.NET", ".NET"),
        ("problem-solving", "Problem Solving"),
        ("machine\nlearning", "Machine Learning"),
    ],
)
def test_aliases_resolve_to_one_canonical_name(text, expected):
    assert extract_skills(f"Worked with {text}.") == {expected}


def test_extracts_skills_from_punctuated_lists():
    text = "Skills: Python,FastAPI/Docker; (Redis) | AWS, CI/CD."

    assert extract_skills(text) == {
        "Python",
        "FastAPI",
        "Docker",
        "Redis",
        "AWS",
        "CI/CD",
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("JavaScript", {"JavaScript"}),
        ("Java", {"Java"}),
        ("C++", {"C++"}),
        ("C#", {"C#"}),
        ("C/C++", {"C", "C++"}),
        ("Objective-C", {"Objective-C"}),
        ("MySQL", {"MySQL"}),
        ("React Native", {"React Native"}),
        ("Node.js", {"Node.js"}),
        ("GitHub Actions", {"GitHub Actions"}),
    ],
)
def test_similar_names_stay_distinct(text, expected):
    assert extract_skills(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "A chemical reaction occurred in the reactor.",
        "Cooked classic cuisine for a cat cafe.",
        "Always ready to go and excel, with a swift response to rust.",
        "Reported to C-level staff in the R&D team on Go-to-market work.",
        "Portfolio: github.com/example",
        "",
    ],
)
def test_ordinary_text_yields_no_skills(text):
    assert extract_skills(text) == set()
