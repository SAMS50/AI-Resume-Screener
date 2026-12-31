from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from rolefit.core.exceptions import AuthenticationError, PermissionDeniedError
from rolefit.core.security import SessionToken
from rolefit.dao.users import UserDAO
from rolefit.dependencies.database import DatabaseSession
from rolefit.models import Role, User

SESSION_COOKIE = "rolefit_session"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Describes the cookie in the API documentation. The checks are below.
_session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)
SessionCookie = Annotated[str | None, Security(_session_cookie)]


def find_user(
    request: Request, session: Session, cookie: str | None
) -> tuple[User, SessionToken] | None:
    token = request.app.state.accounts.tokens.read(cookie) if cookie else None
    user = UserDAO(session).get(token.user_id) if token else None
    if token and user and user.session_version == token.session_version:
        return user, token
    return None


def check_csrf(request: Request, token: SessionToken) -> None:
    value = request.headers.get(CSRF_HEADER, "")
    if not request.app.state.accounts.tokens.is_csrf_token(value, token.token_id):
        raise PermissionDeniedError(
            "The request could not be verified. Reload the page."
        )


def get_current_user(
    request: Request, session: DatabaseSession, cookie: SessionCookie
) -> User:
    """Return the signed-in user. Unsafe methods also need a valid CSRF token."""
    found = find_user(request, session, cookie)
    if found is None:
        raise AuthenticationError("Sign in to continue.")
    user, token = found
    if request.method not in SAFE_METHODS:
        check_csrf(request, token)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin(user: CurrentUser) -> User:
    # The role comes from the database, so a change applies to open sessions too.
    if user.role != Role.ADMIN:
        raise PermissionDeniedError("Only administrators can do this.")
    return user


CurrentAdmin = Annotated[User, Depends(get_admin)]


def require_same_origin(request: Request) -> None:
    """Protect sign-in and registration, which happen before a CSRF token exists."""
    origin = request.headers.get("origin")
    is_cross_site = request.headers.get("sec-fetch-site") == "cross-site"
    if is_cross_site or (
        origin is not None and urlsplit(origin).netloc != request.headers.get("host")
    ):
        raise PermissionDeniedError("Requests from other sites are not allowed.")
