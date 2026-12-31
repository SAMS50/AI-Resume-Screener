from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rolefit.services.scoring import ScoringMode

SCREENING_EXAMPLE = {
    "match_score": 66.7,
    "matched_skills": ["Postgres", "Python"],
    "missing_skills": ["Docker"],
    "skill_coverage": 0.667,
    "text_similarity": 0.669,
    "scoring_mode": "hybrid",
    "summary": (
        "The resume shows relevant skills for this role, including Postgres and "
        "Python. However, it gives no evidence of Docker, which makes it a partial "
        "match."
    ),
    "summary_source": "rule_based",
}


class ScreeningResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": SCREENING_EXAMPLE})

    match_score: float = Field(
        ge=0, le=100, description="Relevance estimate in percent"
    )
    matched_skills: list[str]
    missing_skills: list[str] = Field(
        description="Job skills that were not detected in the submitted resume"
    )
    skill_coverage: float | None = Field(
        ge=0,
        le=1,
        description="Null when no skills are recognized in the job description",
    )
    text_similarity: float = Field(ge=0, le=1)
    scoring_mode: ScoringMode
    summary: str
    summary_source: Literal["rule_based"]
