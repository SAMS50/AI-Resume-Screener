import logging
import time
from dataclasses import dataclass, field
from typing import Literal

from pydantic import ValidationError

from rolefit.core.logging import LOGGER_NAME
from rolefit.llm.privacy import (
    find_name_terms,
    has_personal_details,
    remove_personal_details,
)
from rolefit.llm.prompt import Passage, build_request, contains_injection
from rolefit.llm.provider import FailureReason, LLMError, LLMProvider
from rolefit.llm.retry import RetryPolicy, generate_with_retry
from rolefit.llm.schemas import FeedbackDraft, Topic
from rolefit.llm.usage import DailyUsage
from rolefit.llm.verification import (
    has_verdict,
    is_plausible_comment,
    is_supported,
    is_unmet_requirement,
)
from rolefit.rag.retrieval import Evidence, find_evidence
from rolefit.services.scoring import ScreeningResult

PASSAGE_COUNT = 5
MAX_JOB_LENGTH = 6_000

FallbackReason = (
    Literal["unavailable", "daily_limit", "no_evidence", "unsafe_input", "unsupported"]
    | FailureReason
)

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class Strength:
    topic: Topic
    claim: str
    quote: str
    relevance: str | None


@dataclass(frozen=True)
class Gap:
    requirement: str
    suggestion: str


@dataclass(frozen=True)
class AIAnalysis:
    provider: str
    model: str
    overview: str
    strengths: list[Strength]
    gaps: list[Gap]


class AnalysisUnavailableError(Exception):
    def __init__(self, reason: FallbackReason) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class AIAnalyzer:
    provider: LLMProvider
    usage: DailyUsage
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)

    def analyze(
        self,
        evidence: list[Evidence],
        resume_text: str,
        job_description: str,
        result: ScreeningResult,
    ) -> AIAnalysis:
        """Return verified feedback, or raise AnalysisUnavailableError.

        The evidence must come from `find_private_evidence`.
        """
        started = time.perf_counter()
        outcome = "completed"
        try:
            return self._analyze(evidence, resume_text, job_description, result)
        except AnalysisUnavailableError as error:
            outcome = error.reason
            raise
        finally:
            duration = round(1000 * (time.perf_counter() - started), 1)
            fields = {"outcome": outcome, "duration_ms": duration}
            logger.info("ai analysis", extra={"fields": fields})

    def _analyze(
        self,
        evidence: list[Evidence],
        resume_text: str,
        job_description: str,
        result: ScreeningResult,
    ) -> AIAnalysis:
        job = remove_personal_details(job_description)[:MAX_JOB_LENGTH]
        if contains_injection(job):
            raise AnalysisUnavailableError("unsafe_input")
        passages = _select_passages(evidence)
        request = build_request(passages, job, result)
        name_terms = find_name_terms(resume_text, job_description)
        if has_personal_details(request.data) or any(
            has_personal_details(passage.text, name_terms) for passage in passages
        ):
            raise AnalysisUnavailableError("unavailable")

        if not self.usage.reserve():
            raise AnalysisUnavailableError("daily_limit")
        try:
            output = generate_with_retry(self.provider, request, self.retry_policy)
            draft = FeedbackDraft.model_validate_json(output)
        except LLMError as error:
            raise AnalysisUnavailableError(error.reason) from None
        except ValidationError:
            raise AnalysisUnavailableError("invalid_response") from None

        sources = "\n\n".join([*(passage.text for passage in passages), job])
        strengths = [
            Strength(
                item.topic,
                item.claim,
                item.quote,
                item.relevance
                if item.relevance and is_plausible_comment(item.relevance, sources)
                else None,
            )
            for item in draft.strengths
            if 0 <= item.passage_id < len(passages)
            and is_supported(item, passages[item.passage_id].text)
        ]
        gaps = [
            Gap(item.requirement, item.suggestion)
            for item in draft.gaps
            if is_unmet_requirement(item.requirement, job, resume_text)
            and not has_verdict(item.suggestion)
        ]
        if not is_plausible_comment(draft.overview, sources) or not (strengths or gaps):
            raise AnalysisUnavailableError("unsupported")
        return AIAnalysis(
            provider=self.provider.name,
            model=self.provider.model,
            overview=draft.overview,
            strengths=strengths,
            gaps=gaps,
        )


def find_private_evidence(resume_text: str, job_description: str) -> list[Evidence]:
    """Retrieve passages from the resume without contact details or the name.

    Filtering first keeps a detail from being cut in two and missed.
    """
    name_terms = find_name_terms(resume_text, job_description)
    resume = remove_personal_details(resume_text, name_terms)
    return find_evidence(resume, job_description, top_k=PASSAGE_COUNT)


def _select_passages(evidence: list[Evidence]) -> list[Passage]:
    if not evidence:
        raise AnalysisUnavailableError("no_evidence")
    passages = [
        Passage(item.text, item.section)
        for item in evidence
        if not contains_injection(item.text)
    ]
    if not passages:
        raise AnalysisUnavailableError("unsafe_input")
    return passages
