from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form

from rolefit.core.exceptions import InvalidInputError
from rolefit.dependencies.ai import AvailableAIAnalyzer
from rolefit.dependencies.screening import ValidScreeningInput
from rolefit.rag.retrieval import EVIDENCE_COUNT, Evidence, find_evidence
from rolefit.schemas.errors import error_responses
from rolefit.schemas.screening import (
    EnhancedScreeningResponse,
    EvidenceScreeningResponse,
)
from rolefit.services.ai_analysis import (
    AnalysisUnavailableError,
    find_private_evidence,
)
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

EVIDENCE_DESCRIPTION = (
    "Send the resume either as `resume_text` or as `resume_file`, not both.\n\n"
    "The same input always gives the same result. Nothing is stored. Passages "
    "are copied from the resume and do not affect the score."
)
ENHANCED_DESCRIPTION = (
    "Works like `/api/analyze/evidence` and adds feedback written by a model.\n\n"
    "The model receives the retrieved resume passages, the job description and "
    "the screening results. Contact details and a name on the first line of "
    "the resume are replaced with `[removed]` before the passages are chosen. "
    "Each strength must quote a passage. The score, skills and summary do not "
    "depend on the model. If the AI feedback fails, the response is still "
    "successful and `fallback_reason` says why."
)


@router.post(
    "/analyze/evidence",
    summary="Screen a resume and quote related passages",
    description=EVIDENCE_DESCRIPTION,
)
def analyze_with_evidence(submission: ValidScreeningInput) -> EvidenceScreeningResponse:
    result = screen_resume(submission.resume, submission.job_description)
    evidence = find_evidence(submission.resume, submission.job_description)
    return EvidenceScreeningResponse(**_describe(result, evidence))


@router.post(
    "/analyze/enhanced",
    summary="Screen a resume and add AI feedback",
    description=ENHANCED_DESCRIPTION,
)
def analyze_with_ai(
    submission: ValidScreeningInput,
    ai_analyzer: AvailableAIAnalyzer,
    ai_consent: AIConsent = False,
) -> EnhancedScreeningResponse:
    if not ai_consent:
        raise InvalidInputError(
            "Confirm the AI feedback conditions, or use the standard analysis."
        )
    result = screen_resume(submission.resume, submission.job_description)
    evidence = find_private_evidence(submission.resume, submission.job_description)
    analysis = reason = None
    if ai_analyzer:
        try:
            analysis = ai_analyzer.analyze(
                evidence, submission.resume, submission.job_description, result
            )
        except AnalysisUnavailableError as error:
            reason = error.reason
    else:
        reason = "unavailable"

    return EnhancedScreeningResponse(
        **_describe(result, evidence),
        analysis_source="nlp_and_llm" if analysis else "nlp",
        ai_analysis=asdict(analysis) if analysis else None,
        fallback_reason=reason,
    )


def _describe(result: ScreeningResult, evidence: list[Evidence]) -> dict:
    return {
        **asdict(result),
        "summary": summarize(result),
        "summary_source": "rule_based",
        "evidence": [
            {
                "text": item.text,
                "relevance": item.relevance,
                "matched_skills": item.matched_skills,
            }
            for item in evidence[:EVIDENCE_COUNT]
        ],
    }
