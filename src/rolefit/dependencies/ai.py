import ipaddress
from typing import Annotated

from fastapi import Depends, Request

from rolefit.services.ai_analysis import AIAnalyzer


def get_sample_analyzer(request: Request) -> AIAnalyzer | None:
    """Return the analyzer for the fictional sample, which anyone may use."""
    return request.app.state.ai_analyzer


def get_ai_analyzer(request: Request) -> AIAnalyzer | None:
    """Return the analyzer for submitted text.

    Google forbids sending personal information without billing. With billing, the
    daily limit does not survive a restart, so only this computer may cause costs.
    """
    is_allowed = request.app.state.is_billing_confirmed and _is_local(request)
    return request.app.state.ai_analyzer if is_allowed else None


def _is_local(request: Request) -> bool:
    if "x-forwarded-for" in request.headers or request.client is None:
        return False
    try:
        return ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False


SampleAnalyzer = Annotated[AIAnalyzer | None, Depends(get_sample_analyzer)]
AvailableAIAnalyzer = Annotated[AIAnalyzer | None, Depends(get_ai_analyzer)]
