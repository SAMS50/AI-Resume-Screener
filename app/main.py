import hashlib
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.example import SAMPLE_JOB, SAMPLE_RESUME, build_example
from app.schemas import ErrorResponse, ScreeningResponse
from app.services.parser import PdfError, extract_pdf_text, has_usable_text, is_pdf
from app.services.scoring import SKILL_WEIGHT, TEXT_WEIGHT, screen_resume
from app.services.summarizer import summarize

APP_DIR = Path(__file__).parent
STATIC_DIR = APP_DIR / "static"
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_TEXT_LENGTH = 50_000

app = FastAPI(
    title="RoleFit",
    description="Estimates how relevant a resume is to a job description.",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=APP_DIR / "templates")


def asset_url(name: str) -> str:
    # The content hash makes browsers fetch a file again whenever it changes.
    digest = hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()
    return f"/static/{name}?v={digest[:8]}"


templates.env.globals["asset"] = asset_url
templates.env.globals["example"] = build_example()


@app.get("/", include_in_schema=False)
def home_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "home.html")


@app.get("/features", include_in_schema=False)
def features_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "features.html")


@app.get("/how-it-works", include_in_schema=False)
def how_it_works_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "how_it_works.html")


@app.get("/screen", include_in_schema=False)
def screening_page(request: Request) -> HTMLResponse:
    page_data = {
        "sample": {"resume": SAMPLE_RESUME, "job": SAMPLE_JOB},
        "weights": {"skills": 100 * SKILL_WEIGHT, "text": 100 * TEXT_WEIGHT},
    }
    return templates.TemplateResponse(request, "screen.html", {"page_data": page_data})


@app.get("/about", include_in_schema=False)
def about_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "about.html")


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
