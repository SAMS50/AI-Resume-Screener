import pytest

from rolefit.services.scoring import calculate_text_similarity, screen_resume

JOB_DESCRIPTION = (
    "We are hiring a backend developer to build REST APIs with Python, FastAPI "
    "and PostgreSQL. Experience with Docker is expected."
)
BACKEND_RESUME = (
    "Backend developer who built RESTful APIs in Python and FastAPI, backed by "
    "Postgres."
)
CHEF_RESUME = (
    "Head chef with ten years of experience running a restaurant kitchen, "
    "planning menus and training staff."
)
JOB_WITHOUT_SKILLS = (
    "Seeking a florist to arrange wedding bouquets and greet customers."
)


def test_splits_job_skills_into_matched_and_missing():
    result = screen_resume(BACKEND_RESUME + " Also knows Java.", JOB_DESCRIPTION)

    assert result.matched_skills == ["FastAPI", "Postgres", "Python", "REST API"]
    assert result.missing_skills == ["Docker"]
    assert result.skill_coverage == pytest.approx(4 / 5)


def test_score_combines_coverage_and_similarity():
    result = screen_resume(BACKEND_RESUME, JOB_DESCRIPTION)

    expected = 100 * (0.75 * result.skill_coverage + 0.25 * result.text_similarity)
    assert result.scoring_mode == "hybrid"
    assert 0 < result.text_similarity < 1
    assert result.match_score == pytest.approx(expected, abs=0.05)


def test_identical_texts_score_100():
    assert screen_resume(JOB_DESCRIPTION, JOB_DESCRIPTION).match_score == 100


def test_unrelated_texts_score_zero():
    assert screen_resume("Plays violin.", JOB_DESCRIPTION).match_score == 0


def test_same_inputs_give_same_result():
    first = screen_resume(BACKEND_RESUME, JOB_DESCRIPTION)

    assert screen_resume(BACKEND_RESUME, JOB_DESCRIPTION) == first


def test_relevant_resume_scores_higher_than_irrelevant_one():
    relevant = screen_resume(BACKEND_RESUME, JOB_DESCRIPTION)
    irrelevant = screen_resume(CHEF_RESUME, JOB_DESCRIPTION)

    assert relevant.match_score > irrelevant.match_score


def test_job_without_recognized_skills_uses_text_similarity():
    resume = "Florist who arranges wedding bouquets. Uses Excel."
    result = screen_resume(resume, JOB_WITHOUT_SKILLS)

    assert result.scoring_mode == "text_similarity_only"
    assert result.skill_coverage is None
    assert result.matched_skills == result.missing_skills == []
    assert result.match_score == pytest.approx(100 * result.text_similarity, abs=0.05)
    assert result.match_score > 0


@pytest.mark.parametrize("resume", ["", "the and of", "!!! ???"])
def test_text_without_usable_words_has_zero_similarity(resume):
    assert calculate_text_similarity(resume, resume) == 0


def test_repeating_a_keyword_does_not_inflate_the_score():
    original = screen_resume(BACKEND_RESUME, JOB_DESCRIPTION)
    stuffed = screen_resume(BACKEND_RESUME + " Python" * 200, JOB_DESCRIPTION)

    assert stuffed.skill_coverage == original.skill_coverage
    assert stuffed.match_score <= original.match_score + 1
