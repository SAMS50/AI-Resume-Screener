import ipaddress
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from rolefit.dependencies.auth import SAFE_METHODS, SessionCookie, check_csrf, find_user
from rolefit.services.ai_analysis import AIAnalyzer, FallbackReason


@dataclass(frozen=True)
class AIAccess:
    analyzer: AIAnalyzer | None
    denied_reason: FallbackReason | None = None


def get_ai_access(request: Request, cookie: SessionCookie) -> AIAccess:
    """Allow AI analysis for signed-in users.

    Without accounts there is no stored daily limit, so only requests from this
    computer are allowed.
    """
    analyzer: AIAnalyzer | None = request.app.state.ai_analyzer
    accounts = request.app.state.accounts
    if analyzer is None or (accounts is None and not _is_local(request)):
        return AIAccess(None, "unavailable")
    if accounts is None:
        return AIAccess(analyzer)

    try:
        with Session(accounts.engine) as session:
            found = find_user(request, session, cookie)
    except SQLAlchemyError:
        # Screening keeps working without the database.
        return AIAccess(None, "unavailable")
    if found is None:
        return AIAccess(None, "sign_in_required")
    if request.method not in SAFE_METHODS:
        check_csrf(request, found[1])
    return AIAccess(analyzer)


def _is_local(request: Request) -> bool:
    if "x-forwarded-for" in request.headers or request.client is None:
        return False
    try:
        return ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        return False


CurrentAIAccess = Annotated[AIAccess, Depends(get_ai_access)]
