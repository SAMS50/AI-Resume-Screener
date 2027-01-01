"""Calls the real Gemini API with fictional results. Runs only when asked to.

Set RUN_LIVE_AI_TESTS=1 and GEMINI_API_KEY. Each run makes two analyses.
"""

import os

import pytest

from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB, SAMPLE_RESUME
from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.usage import InMemoryDailyUsage
from rolefit.services.ai_analysis import AIAnalyzer
from rolefit.services.scoring import screen_resume

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_AI_TESTS") != "1", reason="Live AI tests are opt-in"
)


def test_feedback_depends_on_the_screening_result():
    settings = Settings()
    provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    analyzer = AIAnalyzer(provider, InMemoryDailyUsage(limit=2))

    backend = analyzer.analyze(screen_resume(SAMPLE_RESUME, SAMPLE_JOB))
    mobile = analyzer.analyze(screen_resume("Kotlin and Git", "Kotlin, Java, Firebase"))

    print(backend, mobile, sep="\n")
    assert backend.overview != mobile.overview
    assert {skill for item in mobile.suggestions for skill in item.skills} <= {
        "Java",
        "Firebase",
    }
