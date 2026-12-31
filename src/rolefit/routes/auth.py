from fastapi import APIRouter, Depends, Request, Response

from rolefit.core.exceptions import AuthenticationError
from rolefit.dependencies.auth import (
    SESSION_COOKIE,
    CurrentUser,
    SessionCookie,
    require_same_origin,
)
from rolefit.dependencies.database import DatabaseSession
from rolefit.middlewares.request_limits import get_client_address
from rolefit.schemas.accounts import (
    Credentials,
    Registration,
    SessionResponse,
    UserResponse,
)
from rolefit.schemas.errors import error_responses
from rolefit.services.accounts import authenticate, create_user, end_sessions

router = APIRouter(
    prefix="/api/auth", tags=["Accounts"], responses=error_responses(422, 429, 503)
)


@router.post(
    "/register",
    status_code=201,
    summary="Create an account",
    dependencies=[Depends(require_same_origin)],
    responses=error_responses(403, 409),
)
def register(registration: Registration, session: DatabaseSession) -> UserResponse:
    """New accounts always have the role USER."""
    user = create_user(session, registration.email, registration.password)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    summary="Sign in",
    dependencies=[Depends(require_same_origin)],
    responses=error_responses(401, 403),
)
def login(
    credentials: Credentials,
    request: Request,
    response: Response,
    session: DatabaseSession,
) -> SessionResponse:
    """Sets the session cookie and returns the CSRF token for later requests."""
    accounts = request.app.state.accounts
    client = get_client_address(request.scope, accounts.trusted_proxy_hops)
    accounts.sign_in_limiter.check(credentials.email, client)

    user = authenticate(session, credentials.email, credentials.password)
    token, csrf_token = accounts.tokens.issue(user.id, user.session_version)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(accounts.tokens.lifetime.total_seconds()),
        secure=accounts.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return SessionResponse(
        user=UserResponse.model_validate(user), csrf_token=csrf_token
    )


@router.get("/me", summary="Show the signed-in user", responses=error_responses(401))
def show_session(
    user: CurrentUser, cookie: SessionCookie, request: Request
) -> SessionResponse:
    tokens = request.app.state.accounts.tokens
    token = tokens.read(cookie or "")
    if token is None:
        # The session expired between the two checks.
        raise AuthenticationError("Sign in to continue.")
    return SessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=tokens.csrf_token(token.token_id),
    )


@router.post(
    "/logout",
    status_code=204,
    summary="Sign out on every device",
    responses=error_responses(401, 403),
)
def logout(user: CurrentUser, session: DatabaseSession, response: Response) -> None:
    end_sessions(session, user)
    response.delete_cookie(SESSION_COOKIE)
