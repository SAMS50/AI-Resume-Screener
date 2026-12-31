from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, File, Form, UploadFile

from rolefit.services.resume_input import read_resume, validate_text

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


@dataclass(frozen=True)
class ScreeningInput:
    resume: str
    job_description: str


def read_screening_input(
    job_description: JobDescription = "",
    resume_text: ResumeText = "",
    resume_file: ResumeFile = None,
) -> ScreeningInput:
    resume = read_resume(resume_text, resume_file.file if resume_file else None)
    validate_text("job description", job_description)
    return ScreeningInput(resume, job_description)


ValidScreeningInput = Annotated[ScreeningInput, Depends(read_screening_input)]
