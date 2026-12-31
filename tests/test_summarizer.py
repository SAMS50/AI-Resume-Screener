import pytest

from app.services.scoring import ScreeningResult
from app.services.summarizer import summarize


def make_result(score, matched=(), missing=(), mode="hybrid"):
    return ScreeningResult(
        match_score=score,
        matched_skills=list(matched),
        missing_skills=list(missing),
        skill_coverage=None,
        text_similarity=0.2,
        scoring_mode=mode,
    )


def test_mentions_score_matched_and_missing_skills():
    summary = summarize(make_result(55.5, ["Python", "SQL"], ["Docker"]))

    assert summary == (
        "The resume shows a partial match for this job description, with a score "
        "of 55.5%. It mentions Python and SQL. Not detected in the resume: Docker."
    )


@pytest.mark.parametrize(
    ("score", "description"),
    [
        (100, "strong"),
        (70, "strong"),
        (69.9, "partial"),
        (40, "partial"),
        (39.9, "weak"),
    ],
)
def test_wording_follows_the_score(score, description):
    summary = summarize(make_result(score, ["Python"], ["Docker"]))

    assert f"a {description} match" in summary


def test_long_skill_lists_are_shortened():
    matched = ["AWS", "Bash", "CSS", "Docker", "Excel", "Flask", "Git"]

    summary = summarize(make_result(90, matched))

    assert "AWS, Bash, CSS, Docker, Excel and 2 more." in summary
    assert "All recognized job skills were detected." in summary


def test_no_matched_skills():
    summary = summarize(make_result(3, missing=["Python", "SQL"]))

    assert "None of the recognized job skills were detected." in summary
    assert "The job asks for Python and SQL." in summary


def test_fallback_mode_explains_that_skills_were_not_compared():
    summary = summarize(make_result(12, mode="text_similarity_only"))

    assert "12%" in summary
    assert "skills could not be compared" in summary
