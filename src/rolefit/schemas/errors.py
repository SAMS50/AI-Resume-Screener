from pydantic import BaseModel, Field

ERROR_EXAMPLES = {
    401: "Sign in to continue.",
    403: "Only administrators can do this.",
    404: "This job does not exist or is not available.",
    409: "An account with this email already exists.",
    413: "The PDF is larger than the 5 MB limit.",
    415: "The uploaded file is not a PDF.",
    422: "The resume does not contain any readable text.",
    429: "Too many requests. Wait a moment and try again.",
    500: "Something went wrong. Try again.",
    503: "Accounts are not available on this server.",
}


class ErrorResponse(BaseModel):
    detail: str = Field(description="A message that can be shown to the user")


def error_responses(*statuses: int) -> dict[int | str, dict]:
    return {
        status: {
            "model": ErrorResponse,
            "content": {
                "application/json": {"example": {"detail": ERROR_EXAMPLES[status]}}
            },
        }
        for status in statuses
    }


class ValidationIssue(BaseModel):
    type: str
    loc: list[str | int]
    msg: str


class LegacyErrorResponse(BaseModel):
    detail: str | list[ValidationIssue] = Field(
        description="A message, or a list of issues when a form field is malformed"
    )
