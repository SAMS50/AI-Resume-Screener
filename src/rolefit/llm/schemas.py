from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CommentDraft(StrictModel):
    skills: list[str] = Field(
        min_length=1, max_length=5, description="Skill names copied from the input"
    )
    comment: str = Field(
        min_length=10, max_length=300, description="One or two short sentences"
    )


class FeedbackDraft(StrictModel):
    """What the model returns. Nothing in it is trusted until it is checked."""

    overview: str = Field(min_length=10, max_length=400)
    strengths: list[CommentDraft] = Field(
        max_length=3, description="About matched_skills only"
    )
    suggestions: list[CommentDraft] = Field(
        max_length=3, description="About missing_skills only"
    )
