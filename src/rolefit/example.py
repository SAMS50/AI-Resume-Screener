"""The fictional sample, and the real screening result shown on the product pages."""

from dataclasses import asdict

from markupsafe import Markup, escape

from rolefit.services.scoring import SKILL_WEIGHT, TEXT_WEIGHT, screen_resume
from rolefit.services.skills import SKILL_REGEX, extract_skills
from rolefit.services.summarizer import summarize

SAMPLE_RESUME = """\
Asha Example
Backend Developer

Summary
Developer with experience building web services and internal tools.

Skills
Python, FastAPI, PostgreSQL, Git, JavaScript, HTML, CSS

Projects
Library Tracker: built a RESTful API with FastAPI and PostgreSQL for managing book \
loans, with unit tests in Pytest.
Expense Dashboard: created a small JavaScript frontend for monthly spending reports."""

SAMPLE_JOB = """\
Junior Backend Developer

We are looking for a developer to build and maintain REST APIs for our web services. \
You should know Python, FastAPI and PostgreSQL, and use Git daily. Experience with \
Docker, AWS and CI/CD is a plus."""


def highlight_skills(text: str) -> Markup:
    return Markup(SKILL_REGEX.sub(r"<mark>\g<0></mark>", str(escape(text))))


def build_example() -> dict:
    result = screen_resume(SAMPLE_RESUME, SAMPLE_JOB)
    resume_only = extract_skills(SAMPLE_RESUME) - extract_skills(SAMPLE_JOB)
    return {
        **asdict(result),
        "summary": summarize(result),
        "job_title": SAMPLE_JOB.splitlines()[0],
        "job_skill_count": len(result.matched_skills) + len(result.missing_skills),
        "resume_only_skills": sorted(resume_only, key=str.lower),
        "coverage_points": round(100 * SKILL_WEIGHT * result.skill_coverage, 1),
        "similarity_points": round(100 * TEXT_WEIGHT * result.text_similarity, 1),
        "resume_html": highlight_skills(SAMPLE_RESUME),
        "job_html": highlight_skills(SAMPLE_JOB),
    }
