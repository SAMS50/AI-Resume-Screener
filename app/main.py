from dataclasses import asdict
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.sample import SAMPLE_JOB, SAMPLE_RESUME
from app.schemas import ErrorResponse, ScreeningResponse
from app.services.parser import PdfError, extract_pdf_text, has_usable_text, is_pdf
from app.services.scoring import screen_resume
from app.services.summarizer import summarize

APP_DIR = Path(__file__).parent
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_TEXT_LENGTH = 50_000

app = FastAPI(
    title="RoleFit",
    description="Estimates how relevant a resume is to a job description.",
)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")

# The published example is real engine output for the built-in sample.
EXAMPLE_RESULT = screen_resume(SAMPLE_RESUME, SAMPLE_JOB)


@app.get("/", include_in_schema=False)
def landing_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "landing.html", {"example": EXAMPLE_RESULT}
    )


@app.get("/screen", include_in_schema=False)
def screening_page(request: Request) -> HTMLResponse:
    sample = {"resume": SAMPLE_RESUME, "job": SAMPLE_JOB}
    return templates.TemplateResponse(request, "screen.html", {"sample": sample})


@app.get("/about", include_in_schema=False)
def about_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "about.html", {"example": EXAMPLE_RESULT}
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# A regular function, so FastAPI runs the CPU-bound work in a thread pool.
@app.post(
    "/api/analyze",
    responses={status: {"model": ErrorResponse} for status in (413, 415, 422)},
)
def analyze(
    job_description: Annotated[str, Form()] = "",
    resume_text: Annotated[str, Form()] = "",
    resume_file: Annotated[UploadFile | None, File(description="PDF, 5 MB max")] = None,
) -> ScreeningResponse:
    if resume_file and resume_text.strip():
        raise HTTPException(422, "Provide the resume as text or as a PDF, not both.")

    resume = read_pdf_upload(resume_file) if resume_file else resume_text
    validate_text("resume", resume)
    validate_text("job description", job_description)

    result = screen_resume(resume, job_description)
    return ScreeningResponse(
        **asdict(result), summary=summarize(result), summary_source="rule_based"
    )


def read_pdf_upload(upload: UploadFile) -> str:
    data = upload.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(413, "The PDF is larger than the 5 MB limit.")
    if not is_pdf(data):
        raise HTTPException(415, "The uploaded file is not a PDF.")
    try:
        return extract_pdf_text(data)
    except PdfError as error:
        raise HTTPException(422, str(error)) from error


def validate_text(label: str, text: str) -> None:
    if not has_usable_text(text):
        raise HTTPException(422, f"The {label} does not contain any readable text.")
    if len(text) > MAX_TEXT_LENGTH:
        raise HTTPException(
            413, f"The {label} is longer than {MAX_TEXT_LENGTH:,} characters."
        )
