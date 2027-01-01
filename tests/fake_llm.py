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
    overview: str = "Your resume covers part of what the job asks for.",
    strengths: tuple[tuple[list[str], str], ...] = (),
    suggestions: tuple[tuple[list[str], str], ...] = (),
) -> str:
    return json.dumps(
        {
            "overview": overview,
            "strengths": [_make_comment(*item) for item in strengths],
            "suggestions": [_make_comment(*item) for item in suggestions],
        }
    )


def _make_comment(skills: list[str], comment: str) -> dict:
    return {"skills": skills, "comment": comment}
