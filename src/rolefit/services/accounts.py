from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from rolefit.core.exceptions import (
    AuthenticationError,
    ConflictError,
    TooManyAttemptsError,
)
from rolefit.core.rate_limit import SlidingWindowLimiter
from rolefit.core.security import hash_password, verify_password
from rolefit.dao.users import UserDAO
from rolefit.models import Role, User

ATTEMPT_WINDOW_SECONDS = 15 * 60


class SignInLimiter:
    """Slows down password guessing against one account and by one client."""

    def __init__(self) -> None:
        self._per_client = SlidingWindowLimiter(5, ATTEMPT_WINDOW_SECONDS)
        self._per_account = SlidingWindowLimiter(20, ATTEMPT_WINDOW_SECONDS)

    def check(self, email: str, client: str) -> None:
        email = normalize_email(email)
        wait = self._per_client.hit(f"{client} {email}")
        wait = wait or self._per_account.hit(email)
        if wait:
            raise TooManyAttemptsError("Too many sign-in attempts. Try later.", wait)


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def create_user(
    session: Session, email: str, password: str, role: Role = Role.USER
) -> User:
    users = UserDAO(session)
    email = normalize_email(email)
    if users.get_by_email(email):
        raise ConflictError("An account with this email already exists.")
    user = User(email=email, password_hash=hash_password(password), role=role)
    users.add(user)
    try:
        session.commit()
    except IntegrityError:
        # Another request registered the same email in the meantime.
        session.rollback()
        raise ConflictError("An account with this email already exists.") from None
    return user


def authenticate(session: Session, email: str, password: str) -> User:
    user = UserDAO(session).get_by_email(normalize_email(email))
    if not verify_password(password, user.password_hash if user else None) or not user:
        raise AuthenticationError("The email or password is incorrect.")
    return user


def end_sessions(session: Session, user: User) -> None:
    user.session_version = User.session_version + 1
    session.commit()
