from dataclasses import asdict

from fastapi import APIRouter

from rolefit.dependencies.screening import ScreeningInput, ValidScreeningInput
from rolefit.rag.retrieval import find_evidence
from rolefit.schemas.errors import error_responses
from rolefit.schemas.screening import EvidenceScreeningResponse, ScreeningResponse
from rolefit.services.scoring import screen_resume
from rolefit.services.summarizer import summarize

router = APIRouter(
    prefix="/api",
    tags=["Screening"],
    responses=error_responses(413, 415, 422, 429, 500),
)


# Regular functions, so FastAPI runs the CPU-bound work in a thread pool.
@router.post("/analyze", summary="Screen a resume against a job description")
def analyze(submission: ValidScreeningInput) -> ScreeningResponse:
    """Send the resume either as `resume_text` or as `resume_file`, not both.

    The same input always gives the same result. Nothing is stored.
    """
    return ScreeningResponse(**_screen(submission))


@router.post("/analyze/evidence", summary="Screen a resume and quote related passages")
def analyze_with_evidence(submission: ValidScreeningInput) -> EvidenceScreeningResponse:
    """Works like `/api/analyze` and adds the resume passages closest to the job.

    Passages are copied from the resume. They do not affect the score.
    """
    evidence = find_evidence(submission.resume, submission.job_description)
    return EvidenceScreeningResponse(
        **_screen(submission), evidence=[asdict(item) for item in evidence]
    )


def _screen(submission: ScreeningInput) -> dict:
    result = screen_resume(submission.resume, submission.job_description)
    return {
        **asdict(result),
        "summary": summarize(result),
        "summary_source": "rule_based",
    }
