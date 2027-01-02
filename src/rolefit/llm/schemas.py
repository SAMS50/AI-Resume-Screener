from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Topic = Literal["skills", "project", "experience"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StrengthDraft(StrictModel):
    topic: Topic
    claim: str = Field(
        min_length=10, max_length=240, description="One sentence of facts"
    )
    passage_id: int = Field(description="The id of the passage that supports the claim")
    quote: str = Field(
        min_length=3, max_length=300, description="Words copied from that passage"
    )
    relevance: str = Field(
        max_length=300, description="One sentence on why this matters for the job"
    )


class GapDraft(StrictModel):
    requirement: str = Field(
        min_length=2,
        max_length=200,
        description="A phrase copied from the job description that no passage shows",
    )
    suggestion: str = Field(
        min_length=10, max_length=300, description="One concrete next step"
    )


class FeedbackDraft(StrictModel):
    model_config = ConfigDict(
        json_schema_extra={
            "description": "What the model returns. "
            "Nothing in it is trusted until it is verified."
        }
    )

    overview: str = Field(min_length=10, max_length=500)
    strengths: list[StrengthDraft] = Field(max_length=5)
    gaps: list[GapDraft] = Field(max_length=4)
