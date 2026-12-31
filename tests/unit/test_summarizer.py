import re

import pytest

from rolefit.services.scoring import ScreeningResult
from rolefit.services.summarizer import summarize


def make_result(score, matched=(), missing=(), mode="hybrid"):
    return ScreeningResult(
        match_score=score,
        matched_skills=list(matched),
        missing_skills=list(missing),
        skill_coverage=None,
        text_similarity=0.2,
        scoring_mode=mode,
    )


RESULTS = {
    "all matched": make_result(82.5, ["Python", "SQL"]),
    "strong": make_result(74.5, ["Python", "SQL"], ["Docker"]),
    "partial": make_result(52.5, ["Python", "SQL"], ["AWS", "Docker"]),
    "weak": make_result(23.5, ["Python"], ["AWS", "CI/CD", "Docker"]),
    "none matched": make_result(3.5, missing=["Python", "SQL"]),
    "no job skills": make_result(12.5, mode="text_similarity_only"),
}


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        (
            "all matched",
            "The resume aligns closely with this role. It mentions every skill "
            "recognized in the job description: Python and SQL.",
        ),
        (
            "strong",
            "The resume aligns closely with this role, showing Python and SQL. The "
            "job description also mentions Docker, which the resume does not.",
        ),
        (
            "partial",
            "The resume shows relevant skills for this role, including Python and "
            "SQL. However, it gives no evidence of AWS or Docker, which makes it a "
            "partial match.",
        ),
        (
            "weak",
            "The resume has limited overlap with this role. It mentions Python, but "
            "gives no evidence of AWS, CI/CD or Docker.",
        ),
        (
            "none matched",
            "The resume shows none of the skills recognized in the job description. "
            "The role mentions Python and SQL, so there is little evidence of a fit.",
        ),
    ],
)
def test_explains_strengths_and_gaps(case, expected):
    assert summarize(RESULTS[case]) == expected


@pytest.mark.parametrize("result", RESULTS.values(), ids=RESULTS.keys())
def test_is_concise_and_leaves_out_the_score(result):
    summary = summarize(result)

    assert 2 <= len(re.findall(r"\.(?:\s|$)", summary)) <= 3
    assert "%" not in summary
    assert str(result.match_score) not in summary


@pytest.mark.parametrize(
    ("score", "wording"),
    [
        (70, "aligns closely"),
        (69.9, "partial match"),
        (40, "partial match"),
        (39.9, "limited overlap"),
    ],
)
def test_wording_follows_the_score(score, wording):
    assert wording in summarize(make_result(score, ["Python"], ["Docker"]))


@pytest.mark.parametrize(
    ("score", "wording"),
    [(70, "very similar"), (40, "partly overlaps"), (39.9, "little in common")],
)
def test_without_job_skills_only_wording_is_assessed(score, wording):
    summary = summarize(make_result(score, mode="text_similarity_only"))

    assert "skills could not be compared" in summary
    assert wording in summary


def test_long_skill_lists_are_shortened():
    skills = ["AWS", "Bash", "CSS", "Docker", "Excel", "Flask"]

    assert "AWS, Bash, CSS, Docker, Excel and 1 other skill." in summarize(
        make_result(90, skills)
    )
    assert "AWS, Bash, CSS, Docker, Excel or 2 other skills." in summarize(
        make_result(10, ["Python"], [*skills, "Git"])
    )
