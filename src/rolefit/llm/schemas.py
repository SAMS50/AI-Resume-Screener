from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StrengthDraft(StrictModel):
    claim: str = Field(
        min_length=10, max_length=240, description="One sentence about the resume"
    )
    passage_id: int = Field(description="The id of the passage that supports the claim")
    quote: str = Field(
        min_length=3, max_length=300, description="Words copied from that passage"
    )
    job_need: str = Field(
        max_length=200,
        description="The related phrase copied from the job description, or empty",
    )


class AnalysisDraft(StrictModel):
    """What the model returns. Nothing in it is trusted until it is verified."""

    strengths: list[StrengthDraft] = Field(max_length=4)
    unmet_requirements: list[str] = Field(
        max_length=4,
        description="Phrases copied from the job description that no passage shows",
    )
