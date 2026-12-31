from dataclasses import asdict
from functools import cache
from typing import Annotated

from fastapi import APIRouter, Form

from rolefit.core.exceptions import InvalidInputError
from rolefit.dependencies.ai import AvailableAIAnalyzer, ClientAddress
from rolefit.dependencies.screening import ScreeningInput, ValidScreeningInput
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.recorded import RECORDED_ON, RecordedProvider
from rolefit.llm.usage import InMemoryDailyUsage
from rolefit.rag.retrieval import find_evidence
from rolefit.schemas.errors import LegacyErrorResponse, error_responses
from rolefit.schemas.screening import (
    EnhancedScreeningResponse,
    EvidenceScreeningResponse,
    SampleScreeningResponse,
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
    client: ClientAddress,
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
    result = screen_resume(submission.resume, submission.job_description)
    analysis = reason = None
    if ai_analyzer:
        try:
            analysis = ai_analyzer.analyze(
                submission.resume, submission.job_description, result, client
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


@router.get("/analyze/sample", summary="Show an AI analysis of the fictional sample")
@cache
def show_sample_analysis() -> SampleScreeningResponse:
    """Replays an answer recorded from Gemini. No AI provider is called.

    The answer goes through the same checks as a live one.
    """
    sample = ScreeningInput(SAMPLE_RESUME, SAMPLE_JOB)
    result = screen_resume(sample.resume, sample.job_description)
    analyzer = AIAnalyzer(RecordedProvider(), InMemoryDailyUsage(limit=1))
    analysis = analyzer.analyze(sample.resume, sample.job_description, result)
    return SampleScreeningResponse(
        **_describe(result),
        evidence=_quote_evidence(sample),
        analysis_source="nlp_and_llm",
        ai_analysis=asdict(analysis),
        fallback_reason=None,
        recorded_on=RECORDED_ON,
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
