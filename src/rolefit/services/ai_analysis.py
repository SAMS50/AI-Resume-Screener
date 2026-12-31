import logging
import time
from dataclasses import dataclass, field
from typing import Literal

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from rolefit.core.logging import LOGGER_NAME
from rolefit.core.rate_limit import SlidingWindowLimiter
from rolefit.llm.privacy import find_name_terms, remove_personal_details
from rolefit.llm.prompt import build_request, contains_injection
from rolefit.llm.provider import FailureReason, LLMError, LLMProvider
from rolefit.llm.retry import RetryPolicy, generate_with_retry
from rolefit.llm.schemas import AnalysisDraft
from rolefit.llm.usage import DailyUsage
from rolefit.llm.verification import (
    is_related_need,
    is_supported,
    is_unmet_requirement,
)
from rolefit.rag.retrieval import find_evidence
from rolefit.services.scoring import ScreeningResult

PASSAGE_COUNT = 5
MAX_JOB_LENGTH = 6_000

FallbackReason = (
    Literal[
        "unavailable",
        "daily_limit",
        "client_limit",
        "no_evidence",
        "unsafe_input",
        "unsupported",
    ]
    | FailureReason
)

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class Strength:
    claim: str
    quote: str
    job_need: str | None


@dataclass(frozen=True)
class AIAnalysis:
    provider: str
    model: str
    strengths: list[Strength]
    unmet_requirements: list[str]


class AnalysisUnavailableError(Exception):
    def __init__(self, reason: FallbackReason) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class AIAnalyzer:
    provider: LLMProvider
    usage: DailyUsage
    client_limiter: SlidingWindowLimiter | None = None
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)

    def analyze(
        self,
        resume_text: str,
        job_description: str,
        result: ScreeningResult,
        client: str = "local",
    ) -> AIAnalysis:
        """Return verified findings, or raise AnalysisUnavailableError."""
        started = time.perf_counter()
        outcome = "completed"
        try:
            return self._analyze(resume_text, job_description, result, client)
        except AnalysisUnavailableError as error:
            outcome = error.reason
            raise
        finally:
            duration = round(1000 * (time.perf_counter() - started), 1)
            fields = {"outcome": outcome, "duration_ms": duration}
            logger.info("ai analysis", extra={"fields": fields})

    def _analyze(
        self,
        resume_text: str,
        job_description: str,
        result: ScreeningResult,
        client: str,
    ) -> AIAnalysis:
        job = remove_personal_details(job_description)[:MAX_JOB_LENGTH]
        if contains_injection(job):
            raise AnalysisUnavailableError("unsafe_input")
        passages = _select_passages(resume_text, job_description)

        self._reserve_usage(client)
        request = build_request(passages, job, result)
        try:
            output = generate_with_retry(self.provider, request, self.retry_policy)
            draft = AnalysisDraft.model_validate_json(output)
        except LLMError as error:
            raise AnalysisUnavailableError(error.reason) from None
        except ValidationError:
            raise AnalysisUnavailableError("invalid_response") from None

        analysis = AIAnalysis(
            provider=self.provider.name,
            model=self.provider.model,
            strengths=[
                Strength(
                    strength.claim,
                    strength.quote,
                    strength.job_need
                    if is_related_need(strength.job_need, job, strength.quote)
                    else None,
                )
                for strength in draft.strengths
                if 0 <= strength.passage_id < len(passages)
                and is_supported(strength, passages[strength.passage_id])
            ],
            unmet_requirements=[
                requirement
                for requirement in draft.unmet_requirements
                if is_unmet_requirement(requirement, job, resume_text)
            ],
        )
        if not analysis.strengths and not analysis.unmet_requirements:
            raise AnalysisUnavailableError("unsupported")
        return analysis

    def _reserve_usage(self, client: str) -> None:
        # One visitor must not be able to use up the limit shared by everyone.
        if self.client_limiter and self.client_limiter.hit(client):
            raise AnalysisUnavailableError("client_limit")
        try:
            is_allowed = self.usage.reserve()
        except SQLAlchemyError:
            # Without a working count, no paid call is made.
            raise AnalysisUnavailableError("unavailable") from None
        if not is_allowed:
            raise AnalysisUnavailableError("daily_limit")


def _select_passages(resume_text: str, job_description: str) -> list[str]:
    """Return the passages to send, without contact details or the candidate's name."""
    evidence = find_evidence(resume_text, job_description, top_k=PASSAGE_COUNT)
    if not evidence:
        raise AnalysisUnavailableError("no_evidence")
    safe = [item.text for item in evidence if not contains_injection(item.text)]
    if not safe:
        raise AnalysisUnavailableError("unsafe_input")
    name_terms = find_name_terms(resume_text, job_description)
    return [remove_personal_details(text, name_terms) for text in safe]
