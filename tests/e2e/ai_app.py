"""The application with a scripted AI provider, for end-to-end tests."""

from rolefit.core.settings import Settings
from rolefit.example import SAMPLE_JOB
from rolefit.llm.provider import LLMError, LLMRequest
from rolefit.main import create_app
from tests.fake_llm import FakeProvider, make_output

OUTAGE_WORD = "OUTAGE"

OUTPUT = make_output(
    (
        "The resume lists Python, FastAPI, PostgreSQL and Git.",
        0,
        "Python, FastAPI, PostgreSQL, Git",
    ),
    ("The resume shows an expert in Kubernetes.", 0, "Python, FastAPI"),
    need="You should know Python, FastAPI and PostgreSQL",
    unmet=(SAMPLE_JOB.rsplit(". ", 1)[-1].rstrip("."),),
)


class ScriptedProvider(FakeProvider):
    def generate(self, request: LLMRequest, timeout: float) -> str:
        if OUTAGE_WORD in request.data:
            raise LLMError("provider_error")
        return super().generate(request, timeout)


app = create_app(
    Settings(_env_file=None, gemini_billing_confirmed=True),
    llm_provider=ScriptedProvider(OUTPUT),
)
