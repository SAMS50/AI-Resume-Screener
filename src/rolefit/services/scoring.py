from dataclasses import dataclass
from typing import Literal

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from rolefit.services.skills import extract_skills

SKILL_WEIGHT = 0.75
TEXT_WEIGHT = 0.25

ScoringMode = Literal["hybrid", "text_similarity_only"]


@dataclass(frozen=True)
class ScreeningResult:
    match_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    # None when the job description contains no recognized skills.
    skill_coverage: float | None
    text_similarity: float
    scoring_mode: ScoringMode


def calculate_text_similarity(resume_text: str, job_description: str) -> float:
    # Sublinear term frequency dampens the effect of repeating a keyword.
    vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    try:
        vectors = vectorizer.fit_transform([resume_text, job_description])
    except ValueError:
        # Raised when the texts contain nothing but stop words or punctuation.
        return 0.0
    similarity = float(cosine_similarity(vectors[0], vectors[1])[0, 0])
    # Floating-point error can push identical texts slightly above 1.
    return min(max(similarity, 0.0), 1.0)


def screen_resume(resume_text: str, job_description: str) -> ScreeningResult:
    resume_skills = extract_skills(resume_text)
    job_skills = extract_skills(job_description)
    matched = job_skills & resume_skills
    similarity = calculate_text_similarity(resume_text, job_description)

    coverage: float | None = None
    mode: ScoringMode = "text_similarity_only"
    relevance = similarity
    if job_skills:
        coverage = len(matched) / len(job_skills)
        mode = "hybrid"
        relevance = SKILL_WEIGHT * coverage + TEXT_WEIGHT * similarity

    return ScreeningResult(
        match_score=round(100 * relevance, 1),
        matched_skills=sorted(matched, key=str.lower),
        missing_skills=sorted(job_skills - resume_skills, key=str.lower),
        skill_coverage=coverage,
        text_similarity=similarity,
        scoring_mode=mode,
    )
