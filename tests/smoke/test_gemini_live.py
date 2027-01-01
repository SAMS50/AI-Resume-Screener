"""Calls the real Gemini API with fictional resumes. Runs only when asked to.

Set RUN_LIVE_AI_TESTS=1 and GEMINI_API_KEY. Each run makes two analyses.
"""

import os

import pytest

from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.usage import InMemoryDailyUsage
from rolefit.services.ai_analysis import AIAnalyzer, find_private_evidence
from rolefit.services.scoring import screen_resume

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_AI_TESTS") != "1", reason="Live AI tests are opt-in"
)


OTHER_RESUME = """\
Experience
Support Engineer, Example Telecom
Wrote Python scripts that sort log files.

Projects
Recipe Box: created a Flask website with SQLite for sharing recipes."""


def test_feedback_is_grounded_in_each_resume():
    settings = Settings()
    provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    analyzer = AIAnalyzer(provider, InMemoryDailyUsage(limit=2))

    first, second = (
        analyzer.analyze(
            find_private_evidence(resume, SAMPLE_JOB),
            resume,
            SAMPLE_JOB,
            screen_resume(resume, SAMPLE_JOB),
        )
        for resume in (SAMPLE_RESUME, OTHER_RESUME)
    )

    print(first, second, sep="\n")
    assert first.strengths and second.strengths
    assert all(item.quote in OTHER_RESUME for item in second.strengths)
    assert first.overview != second.overview
