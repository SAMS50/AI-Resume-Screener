import hashlib
import hmac
import secrets
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from pydantic import SecretStr

ALGORITHM = "HS256"
ISSUER = "rolefit"

# OWASP's minimum for Argon2id. Each hash needs 19 MB, so only a few run at once to
# stay within the memory of a small server.
_hasher = PasswordHasher(memory_cost=19_456, time_cost=2, parallelism=1)
_hash_slots = threading.BoundedSemaphore(4)


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


# Checked for unknown accounts, so their response takes as long as for known ones.
_UNKNOWN_ACCOUNT_HASH = hash_password(secrets.token_hex())


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        with _hash_slots:
            _hasher.verify(password_hash or _UNKNOWN_ACCOUNT_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


@dataclass(frozen=True)
class SessionToken:
    user_id: uuid.UUID
    session_version: int
    token_id: str


class SessionTokens:
    """Issues and reads signed session tokens and the CSRF tokens bound to them."""

    def __init__(self, secret: SecretStr, lifetime: timedelta) -> None:
        self._secret = secret.get_secret_value().encode()
        self.lifetime = lifetime

    def issue(self, user_id: uuid.UUID, session_version: int) -> tuple[str, str]:
        """Return a new session token and its CSRF token."""
        now = datetime.now(UTC)
        token_id = secrets.token_urlsafe(16)
        claims = {
            "iss": ISSUER,
            "sub": str(user_id),
            "ver": session_version,
            "jti": token_id,
            "iat": now,
            "exp": now + self.lifetime,
        }
        token = jwt.encode(claims, self._secret, algorithm=ALGORITHM)
        return token, self.csrf_token(token_id)

    def read(self, token: str) -> SessionToken | None:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                issuer=ISSUER,
                options={"require": ["exp", "iat", "iss", "sub", "jti"]},
            )
            return SessionToken(uuid.UUID(claims["sub"]), claims["ver"], claims["jti"])
        except (jwt.InvalidTokenError, KeyError, ValueError):
            return None

    def csrf_token(self, token_id: str) -> str:
        message = f"csrf:{token_id}".encode()
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()

    def is_csrf_token(self, value: str, token_id: str) -> bool:
        return hmac.compare_digest(value.encode(), self.csrf_token(token_id).encode())
