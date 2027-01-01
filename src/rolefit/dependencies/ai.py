
from typing import Annotated

from fastapi import Depends, Request

from rolefit.services.ai_analysis import AIAnalyzer


def get_ai_analyzer(request: Request) -> AIAnalyzer | None:
    return request.app.state.ai_analyzer


AvailableAIAnalyzer = Annotated[
    AIAnalyzer | None,
    Depends(get_ai_analyzer),
]
