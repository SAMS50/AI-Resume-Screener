import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from rolefit.models import Role


class Credentials(BaseModel):
    # Unknown fields, such as a role, are rejected instead of being ignored.
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254, examples=["asha@example.com"])
    password: str = Field(max_length=128, examples=["a long passphrase"])


class Registration(Credentials):
    password: str = Field(min_length=12, max_length=128, examples=["a long passphrase"])


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: Role


class SessionResponse(BaseModel):
    user: UserResponse
    csrf_token: str = Field(
        description="Send as X-CSRF-Token with every request that changes something"
    )
