from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form

from rolefit.core.exceptions import InvalidInputError
from rolefit.dependencies.ai import AvailableAIAnalyzer
from rolefit.dependencies.screening import ScreeningInput, ValidScreeningInput
from rolefit.rag.retrieval import find_evidence
from rolefit.schemas.errors import LegacyErrorResponse, error_responses
from rolefit.schemas.screening import (
    EnhancedScreeningResponse,
    EvidenceScreeningResponse,
    ScreeningResponse,
)
from rolefit.services.ai_analysis import AnalysisUnavailableError
from rolefit.services.scoring import ScreeningResult, screen_resume
from rolefit.services.summarizer import summarize

router = APIRouter(
    prefix="/api",
    tags=["Screening"],
    responses=error_responses(413, 415, 422, 429, 500),
)

AIConsent = Annotated[
    bool,
    Form(
        description="Must be true to send up to five resume passages, the job "
        "description and the screening results to the AI provider. Confirms that they "
        "hold no personal or confidential information, and that you are 18 or older "
        "and outside the EEA, Switzerland and the UK, as Google's free tier requires"
    ),
]


# Regular functions, so FastAPI runs the CPU-bound work in a thread pool.
@router.post(
    "/analyze",
    summary="Screen a resume against a job description",
    responses={422: {"model": LegacyErrorResponse}},
)
def analyze(submission: ValidScreeningInput) -> ScreeningResponse:
    """Send the resume either as `resume_text` or as `resume_file`, not both.

    The same input always gives the same result. Nothing is stored.
    """
    result = screen_resume(submission.resume, submission.job_description)
    return ScreeningResponse(**_describe(result))


@router.post("/analyze/evidence", summary="Screen a resume and quote related passages")
def analyze_with_evidence(submission: ValidScreeningInput) -> EvidenceScreeningResponse:
    """Works like `/api/analyze` and adds the resume passages closest to the job.

    Passages are copied from the resume. They do not affect the score.
    """
    result = screen_resume(submission.resume, submission.job_description)
    return EvidenceScreeningResponse(
        **_describe(result), evidence=_quote_evidence(submission)
    )


@router.post("/analyze/enhanced", summary="Screen a resume and add AI feedback")
def analyze_with_ai(
    submission: ValidScreeningInput,
    ai_analyzer: AvailableAIAnalyzer,
    ai_consent: AIConsent = False,
) -> EnhancedScreeningResponse:
    """Works like `/api/analyze/evidence` and adds feedback written by a model.

    Only for requests from the computer that runs the app. The model receives the
    retrieved resume passages, the job description and the screening results. Each
    strength it returns must quote a passage. The score, skills and summary do not
    depend on it. If the AI feedback fails, the response is still successful and
    `fallback_reason` says why.
    """
    if not ai_consent:
        raise InvalidInputError(
            "Confirm the AI feedback conditions, or use the standard analysis."
        )
    result = screen_resume(submission.resume, submission.job_description)
    analysis = reason = None
    if ai_analyzer:
        try:
            analysis = ai_analyzer.analyze(
                submission.resume, submission.job_description, result
            )
        except AnalysisUnavailableError as error:
            reason = error.reason
    else:
        reason = "unavailable"

    return EnhancedScreeningResponse(
        **_describe(result),
        evidence=_quote_evidence(submission),
        analysis_source="nlp_and_llm" if analysis else "nlp",
        ai_analysis=asdict(analysis) if analysis else None,
        fallback_reason=reason,
    )


def _describe(result: ScreeningResult) -> dict:
    return {
        **asdict(result),
        "summary": summarize(result),
        "summary_source": "rule_based",
    }


def _quote_evidence(submission: ScreeningInput) -> list[dict]:
    evidence = find_evidence(submission.resume, submission.job_description)
    return [asdict(item) for item in evidence]
