"""A real Gemini answer about the fictional sample, for showing AI analysis safely.

Replaying it needs no API key and sends nothing. Record it again when the sample or
the prompt changes.
"""

from datetime import date
from pathlib import Path

from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.provider import LLMRequest

ANSWER_PATH = Path(__file__).with_name("recorded_sample.json")
RECORDED_ON = date(2026, 12, 31)


class RecordedProvider:
    name = GeminiProvider.name
    model = "gemini-3.5-flash-lite"

    def generate(self, request: LLMRequest, timeout: float) -> str:
        return ANSWER_PATH.read_text(encoding="utf-8")
