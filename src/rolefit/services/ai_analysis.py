import logging
import re
import time
from dataclasses import dataclass, field
from typing import Literal

from pydantic import ValidationError

from rolefit.core.logging import LOGGER_NAME
from rolefit.llm.prompt import build_request
from rolefit.llm.provider import FailureReason, LLMError, LLMProvider
from rolefit.llm.retry import RetryPolicy, generate_with_retry
from rolefit.llm.schemas import CommentDraft, FeedbackDraft
from rolefit.llm.usage import DailyUsage
from rolefit.services.scoring import ScreeningResult
from rolefit.services.skills import SKILL_REGEX, extract_skills

FallbackReason = (
    Literal["unavailable", "daily_limit", "no_skills", "unsupported"] | FailureReason
)

# The model only sees skill names, so it cannot know any of this.
UNFOUNDED = re.compile(
    r"\b(?:hir(?:e|ing)|reject\w*|shortlist\w*|years?|experts?|seniority)\b",
    re.IGNORECASE,
)

logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class SkillComment:
    skills: list[str]
    comment: str


@dataclass(frozen=True)
class AIAnalysis:
    provider: str
    model: str
    overview: str
    strengths: list[SkillComment]
    suggestions: list[SkillComment]


class AnalysisUnavailableError(Exception):
    def __init__(self, reason: FallbackReason) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class AIAnalyzer:
    provider: LLMProvider
    usage: DailyUsage
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)

    def analyze(self, result: ScreeningResult) -> AIAnalysis:
        """Return checked feedback, or raise AnalysisUnavailableError.

        Takes only the result, so the submitted texts cannot reach the provider.
        """
        started = time.perf_counter()
        outcome = "completed"
        try:
            return self._analyze(result)
        except AnalysisUnavailableError as error:
            outcome = error.reason
            raise
        finally:
            duration = round(1000 * (time.perf_counter() - started), 1)
            fields = {"outcome": outcome, "duration_ms": duration}
            logger.info("ai analysis", extra={"fields": fields})

    def _analyze(self, result: ScreeningResult) -> AIAnalysis:
        if not result.matched_skills and not result.missing_skills:
            raise AnalysisUnavailableError("no_skills")
        if not self.usage.reserve():
            raise AnalysisUnavailableError("daily_limit")
        try:
            output = generate_with_retry(
                self.provider, build_request(result), self.retry_policy
            )
            draft = FeedbackDraft.model_validate_json(output)
        except LLMError as error:
            raise AnalysisUnavailableError(error.reason) from None
        except ValidationError:
            raise AnalysisUnavailableError("invalid_response") from None

        known = {*result.matched_skills, *result.missing_skills}
        strengths = _keep_supported(draft.strengths, result.matched_skills, known)
        suggestions = _keep_supported(draft.suggestions, result.missing_skills, known)
        if not _is_supported(draft.overview, known) or not (strengths or suggestions):
            raise AnalysisUnavailableError("unsupported")
        return AIAnalysis(
            provider=self.provider.name,
            model=self.provider.model,
            overview=draft.overview,
            strengths=strengths,
            suggestions=suggestions,
        )


def _keep_supported(
    comments: list[CommentDraft], allowed: list[str], known: set[str]
) -> list[SkillComment]:
    return [
        SkillComment(item.skills, item.comment)
        for item in comments
        if set(item.skills) <= set(allowed) and _is_supported(item.comment, known)
    ]


def _is_supported(text: str, known: set[str]) -> bool:
    # In lower case, terms such as "data analysis" are ordinary words.
    named = {
        skill
        for match in SKILL_REGEX.finditer(text)
        if not match[0].islower()
        for skill in extract_skills(match[0])
    }
    return named <= known and not UNFOUNDED.search(text)
