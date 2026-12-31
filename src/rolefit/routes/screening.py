from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form

from rolefit.core.exceptions import InvalidInputError
from rolefit.dependencies.ai import AvailableAIAnalyzer, SampleAnalyzer
from rolefit.dependencies.screening import ScreeningInput, ValidScreeningInput
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.rag.retrieval import find_evidence
from rolefit.schemas.errors import LegacyErrorResponse, error_responses
from rolefit.schemas.screening import (
    EnhancedScreeningResponse,
    EvidenceScreeningResponse,
    ScreeningResponse,
)
from rolefit.services.ai_analysis import AIAnalyzer, AnalysisUnavailableError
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
        description="Must be true to send the job description and resume passages to "
        "the AI provider"
    ),
]

Eligibility = Annotated[
    bool,
    Form(
        description="Must be true to confirm being 18 or older and outside the EEA, "
        "Switzerland and the UK, as Google requires for its free tier"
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


@router.post("/analyze/enhanced", summary="Screen a resume with optional AI analysis")
def analyze_with_ai(
    submission: ValidScreeningInput,
    ai_analyzer: AvailableAIAnalyzer,
    ai_consent: AIConsent = False,
) -> EnhancedScreeningResponse:
    """Works like `/api/analyze/evidence` and adds findings written by a model.

    The score, skills and summary never depend on the model. If the AI analysis
    fails, the response is still successful and `fallback_reason` says why.
    """
    if not ai_consent:
        raise InvalidInputError(
            "Agree to send the text to the AI provider, or use the standard analysis."
        )
    return _screen_with_ai(submission, ai_analyzer)


@router.post(
    "/analyze/sample", summary="Run a live AI analysis of the fictional sample"
)
def analyze_sample(
    analyzer: SampleAnalyzer, is_eligible: Eligibility = False
) -> EnhancedScreeningResponse:
    """Screens the built-in fictional resume. Accepts no resume or job description.

    If the AI analysis fails, the response is still successful and `fallback_reason`
    says why.
    """
    if not is_eligible:
        raise InvalidInputError(
            "Confirm your age and location, or use the standard analysis."
        )
    return _screen_with_ai(ScreeningInput(SAMPLE_RESUME, SAMPLE_JOB), analyzer)


def _screen_with_ai(
    submission: ScreeningInput, ai_analyzer: AIAnalyzer | None
) -> EnhancedScreeningResponse:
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
