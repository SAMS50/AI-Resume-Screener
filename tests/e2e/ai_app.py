"""The application with a scripted AI provider, for end-to-end tests."""

from rolefit.core.settings import Settings
from rolefit.llm.provider import LLMError, LLMRequest
from rolefit.main import create_app
from tests.fake_llm import FakeProvider, make_output

# A skill name, because nothing else from the texts reaches the provider.
OUTAGE_SKILL = "Kafka"

OUTPUT = make_output(
    strengths=((["Python", "FastAPI"], "Python and FastAPI work well together."),),
    suggestions=((["Kubernetes"], "Learn Kubernetes, which the job never mentions."),),
)


class ScriptedProvider(FakeProvider):
    def generate(self, request: LLMRequest, timeout: float) -> str:
        if OUTAGE_SKILL in request.data:
            raise LLMError("provider_error")
        return super().generate(request, timeout)


app = create_app(Settings(_env_file=None), llm_provider=ScriptedProvider(OUTPUT))
