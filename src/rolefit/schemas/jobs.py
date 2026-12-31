import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from rolefit.core.limits import MAX_TEXT_LENGTH

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Description = Annotated[str, StringConstraints(max_length=MAX_TEXT_LENGTH)]


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title = Field(examples=["Backend Developer"])
    description: Description = Field(examples=["Python, PostgreSQL and Docker."])


class JobUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    model_config = ConfigDict(extra="forbid")

    title: Title = Field(default="", examples=["Backend Developer"])
    description: Description = Field(default="", examples=["Python and Docker."])
    is_published: bool = False


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str


class OwnedJobResponse(JobResponse):
    is_published: bool
    created_at: datetime
    updated_at: datetime
