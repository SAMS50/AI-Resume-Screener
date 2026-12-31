from typing import Literal

from pydantic import BaseModel, Field

from rolefit.services.scoring import ScoringMode


class ScreeningResponse(BaseModel):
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


class ErrorResponse(BaseModel):
    detail: str
