"""Calls the real Gemini API with a fictional resume. Runs only when asked to.

Set RUN_LIVE_AI_TESTS=1 and GEMINI_API_KEY. Each run makes one billable analysis.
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


def test_fictional_resume_gives_verified_findings():
    settings = Settings()
    provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    analyzer = AIAnalyzer(provider, InMemoryDailyUsage(limit=1))

    analysis = analyzer.analyze(
        SAMPLE_RESUME, SAMPLE_JOB, screen_resume(SAMPLE_RESUME, SAMPLE_JOB)
    )

    print(analysis)
    assert analysis.strengths or analysis.unmet_requirements
