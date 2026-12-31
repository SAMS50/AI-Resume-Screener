from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from rolefit.schemas.errors import error_responses
from rolefit.schemas.screening import ScreeningResponse
from rolefit.services.resume_input import read_resume, validate_text
from rolefit.services.scoring import screen_resume
from rolefit.services.summarizer import summarize

router = APIRouter(prefix="/api", tags=["Screening"])

ResumeText = Annotated[
    str,
    Form(
        description="Plain text, up to 50,000 characters",
        examples=["Backend developer using Python and PostgreSQL."],
    ),
]
ResumeFile = Annotated[UploadFile | None, File(description="PDF, 5 MB max")]
JobDescription = Annotated[
    str,
    Form(
        description="Plain text, up to 50,000 characters",
        examples=["Backend developer with Python, PostgreSQL and Docker."],
    ),
]


# A regular function, so FastAPI runs the CPU-bound work in a thread pool.
@router.post(
    "/analyze",
    summary="Screen a resume against a job description",
    responses=error_responses(413, 415, 422, 429, 500),
)
def analyze(
    job_description: JobDescription = "",
    resume_text: ResumeText = "",
    resume_file: ResumeFile = None,
) -> ScreeningResponse:
    """Send the resume either as `resume_text` or as `resume_file`, not both.

    The same input always gives the same result. Nothing is stored.
    """
    resume = read_resume(resume_text, resume_file.file if resume_file else None)
    validate_text("job description", job_description)

    result = screen_resume(resume, job_description)
    return ScreeningResponse(
        **asdict(result), summary=summarize(result), summary_source="rule_based"
    )
