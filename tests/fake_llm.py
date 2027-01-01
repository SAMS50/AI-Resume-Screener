import json

from rolefit.llm.provider import LLMRequest


class FakeProvider:
    """Replies with the given outputs in order, then repeats the last one."""

    name = "Fake AI"
    model = "fake-1"

    def __init__(self, *outputs: str | Exception) -> None:
        self._outputs = list(outputs)
        self.requests: list[LLMRequest] = []

    def generate(self, request: LLMRequest, timeout: float) -> str:
        self.requests.append(request)
        output = self._outputs[min(len(self.requests), len(self._outputs)) - 1]
        if isinstance(output, Exception):
            raise output
        return output


def make_output(
    *strengths: tuple[str, int, str],
    gaps: tuple[tuple[str, str], ...] = (),
    overview: str = "Your resume covers part of what the job asks for.",
    relevance: str = "",
) -> str:
    return json.dumps(
        {
            "overview": overview,
            "strengths": [
                {
                    "topic": "skills",
                    "claim": claim,
                    "passage_id": passage_id,
                    "quote": quote,
                    "relevance": relevance,
                }
                for claim, passage_id, quote in strengths
            ],
            "gaps": [
                {"requirement": requirement, "suggestion": suggestion}
                for requirement, suggestion in gaps
            ],
        }
    )
