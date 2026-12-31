import ipaddress
from typing import Annotated

from fastapi import Depends, Request

from rolefit.middlewares.request_limits import get_client_address
from rolefit.services.ai_analysis import AIAnalyzer


def get_ai_analyzer(request: Request) -> AIAnalyzer | None:
    """Return the analyzer if this client may use it.

    Without a stored daily limit, a restart would reset the count, so visitors of a
    deployment must not be able to trigger paid calls.
    """
    state = request.app.state
    is_allowed = state.has_stored_usage or _is_local(request)
    return state.ai_analyzer if is_allowed else None


def _is_local(request: Request) -> bool:
    if "x-forwarded-for" in request.headers or request.client is None:
        return False
    try:
        return ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False


def read_client_address(request: Request) -> str:
    return get_client_address(request.scope, request.app.state.trusted_proxy_hops)


AvailableAIAnalyzer = Annotated[AIAnalyzer | None, Depends(get_ai_analyzer)]
ClientAddress = Annotated[str, Depends(read_client_address)]
