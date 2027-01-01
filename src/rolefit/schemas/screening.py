from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rolefit.services.ai_analysis import FallbackReason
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
EVIDENCE_EXAMPLE = {
    "text": "Backend developer using Python and PostgreSQL.",
    "relevance": 0.952,
    "matched_skills": ["Postgres", "Python"],
}
AI_ANALYSIS_EXAMPLE = {
    "provider": "Google Gemini",
    "model": "gemini-3.5-flash-lite",
    "overview": (
        "Your resume covers the main backend skills for this role. It does not mention "
        "Docker, which the job asks for."
    ),
    "strengths": [
        {
            "skills": ["Python", "Postgres"],
            "comment": "Python and Postgres together cover the core of backend work.",
        }
    ],
    "suggestions": [
        {
            "skills": ["Docker"],
            "comment": "Package a small Python service with Docker and describe it.",
        }
    ],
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


class EvidenceItem(BaseModel):
    text: str = Field(description="A passage copied from the resume")
    relevance: float = Field(
        ge=0, le=1, description="Word similarity to the job description"
    )
    matched_skills: list[str] = Field(description="Job skills found in this passage")


class EvidenceScreeningResponse(ScreeningResponse):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {**SCREENING_EXAMPLE, "evidence": [EVIDENCE_EXAMPLE]}
        }
    )

    evidence: list[EvidenceItem] = Field(
        description="Up to three passages, most relevant first"
    )


class AIComment(BaseModel):
    skills: list[str]
    comment: str


class AIAnalysisResult(BaseModel):
    provider: str
    model: str
    overview: str
    strengths: list[AIComment] = Field(description="About matched skills")
    suggestions: list[AIComment] = Field(description="About missing skills")


class EnhancedScreeningResponse(EvidenceScreeningResponse):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                **SCREENING_EXAMPLE,
                "evidence": [EVIDENCE_EXAMPLE],
                "analysis_source": "nlp_and_llm",
                "ai_analysis": AI_ANALYSIS_EXAMPLE,
                "fallback_reason": None,
            }
        }
    )

    analysis_source: Literal["nlp", "nlp_and_llm"]
    ai_analysis: AIAnalysisResult | None = Field(
        description="Null when only the NLP result is available"
    )
    fallback_reason: FallbackReason | None = Field(
        description="Why the AI analysis is missing"
    )
