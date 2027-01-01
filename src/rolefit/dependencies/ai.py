import ipaddress
from typing import Annotated

from fastapi import Depends, Request

from rolefit.services.ai_analysis import AIAnalyzer


def get_ai_analyzer(request: Request) -> AIAnalyzer | None:
    """Return the analyzer, but only to the computer that runs the app.

    Google's free tier forbids personal information, and visitors of a public site
    could submit real resumes.
    """
    return request.app.state.ai_analyzer if _is_local(request) else None


def _is_local(request: Request) -> bool:
    if "x-forwarded-for" in request.headers or request.client is None:
        return False
    try:
        return ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False


AvailableAIAnalyzer = Annotated[AIAnalyzer | None, Depends(get_ai_analyzer)]
