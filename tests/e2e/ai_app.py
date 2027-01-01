"""The application with a scripted AI provider, for end-to-end tests."""

from rolefit.core.settings import Settings
from rolefit.llm.provider import LLMError, LLMRequest
from rolefit.main import create_app
from tests.fake_llm import FakeProvider, make_output

OUTAGE_WORD = "OUTAGE"

OUTPUT = make_output(
    (
        "Your resume lists Python, FastAPI, PostgreSQL and Git.",
        0,
        "Python, FastAPI, PostgreSQL, Git",
    ),
    ("Your resume shows an expert in Kubernetes.", 0, "Python, FastAPI"),
    gaps=(("Docker", "Run your Library Tracker in Docker."),),
)


class ScriptedProvider(FakeProvider):
    def generate(self, request: LLMRequest, timeout: float) -> str:
        if OUTAGE_WORD in request.data:
            raise LLMError("provider_error")
        return super().generate(request, timeout)


app = create_app(Settings(_env_file=None), llm_provider=ScriptedProvider(OUTPUT))
