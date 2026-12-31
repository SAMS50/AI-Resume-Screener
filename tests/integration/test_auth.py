import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from rolefit.core.security import SessionTokens
from rolefit.dao.users import UserDAO
from rolefit.dependencies.auth import SESSION_COOKIE
from rolefit.models import Role, User
from tests.integration.conftest import JWT_SECRET, PASSWORD

ACCOUNT = {"email": "asha@example.com", "password": PASSWORD}


@pytest.fixture
def client(account_app) -> TestClient:
    return TestClient(account_app, base_url="https://testserver")


def with_cookie(app, token: str) -> TestClient:
    return TestClient(
        app, base_url="https://testserver", cookies={SESSION_COOKIE: token}
    )


def make_token(user_id: str, secret: str = JWT_SECRET, **claims) -> str:
    now = datetime.now(UTC)
    defaults = {
        "iss": "rolefit",
        "sub": user_id,
        "ver": 1,
        "jti": "id",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return jwt.encode(defaults | claims, secret, algorithm="HS256")


def test_register_sign_in_and_sign_out(client):
    registered = client.post("/api/auth/register", json=ACCOUNT)
    signed_in = client.post("/api/auth/login", json=ACCOUNT)

    assert registered.status_code == 201
    assert registered.json()["role"] == "USER"
    assert "password" not in registered.text
    assert client.get("/api/auth/me").json() == signed_in.json()

    csrf = {"X-CSRF-Token": signed_in.json()["csrf_token"]}
    assert client.post("/api/auth/logout", headers=csrf).status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_session_cookie_is_protected(client):
    client.post("/api/auth/register", json=ACCOUNT)

    response = client.post("/api/auth/login", json=ACCOUNT)

    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "max-age=3600"):
        assert attribute in cookie
    assert response.headers["cache-control"] == "no-store"


def test_password_is_stored_as_an_argon2_hash(client, engine):
    client.post("/api/auth/register", json=ACCOUNT)

    with Session(engine) as session:
        user = UserDAO(session).get_by_email(ACCOUNT["email"])
        assert user.password_hash.startswith("$argon2id$")


@pytest.mark.parametrize(
    "change",
    [
        {"role": "ADMIN"},
        {"is_admin": True},
        {"password": "too short"},
        {"password": "a" * 129},
        {"email": "not an email"},
    ],
    ids=["role", "admin-flag", "short", "long", "email"],
)
def test_invalid_or_privileged_registrations_are_rejected(client, engine, change):
    response = client.post("/api/auth/register", json=ACCOUNT | change)

    assert response.status_code == 422
    assert next(iter(change)) in response.json()["detail"]
    with Session(engine) as session:
        assert session.query(User).count() == 0


def test_an_email_can_be_used_once_regardless_of_case(client):
    client.post("/api/auth/register", json=ACCOUNT)

    response = client.post(
        "/api/auth/register", json=ACCOUNT | {"email": "ASHA@example.com"}
    )

    assert response.status_code == 409


def test_wrong_password_and_unknown_account_look_the_same(client):
    client.post("/api/auth/register", json=ACCOUNT)

    wrong = client.post("/api/auth/login", json=ACCOUNT | {"password": "wrong"})
    unknown = client.post(
        "/api/auth/login", json=ACCOUNT | {"email": "ravi@example.com"}
    )

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_repeated_sign_in_attempts_are_blocked_even_with_the_right_password(client):
    client.post("/api/auth/register", json=ACCOUNT)
    for _ in range(5):
        client.post("/api/auth/login", json=ACCOUNT | {"password": "wrong"})

    blocked = client.post("/api/auth/login", json=ACCOUNT)
    other = client.post("/api/auth/login", json=ACCOUNT | {"email": "ravi@example.com"})

    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert other.status_code == 401


def test_letter_case_does_not_lift_the_limit(client):
    emails = ["asha", "Asha", "aSha", "asHa", "ashA", "ASHA"]

    statuses = [
        client.post(
            "/api/auth/login", json=ACCOUNT | {"email": f"{name}@example.com"}
        ).status_code
        for name in emails
    ]

    assert statuses == [401] * 5 + [429]


def test_changing_address_does_not_lift_the_limit_of_an_account(make_account_app):
    client = TestClient(make_account_app(trusted_proxy_hops=1))
    wrong = ACCOUNT | {"password": "wrong"}

    statuses = [
        client.post(
            "/api/auth/login",
            json=wrong,
            headers={"X-Forwarded-For": f"203.0.113.{number}"},
        ).status_code
        for number in range(21)
    ]

    assert statuses == [401] * 20 + [429]


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
@pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/register"])
def test_other_sites_cannot_sign_in_or_register(client, path, headers):
    response = client.post(path, json=ACCOUNT, headers=headers)

    assert response.status_code == 403


def test_own_pages_can_sign_in(client):
    client.post("/api/auth/register", json=ACCOUNT)

    response = client.post(
        "/api/auth/login",
        json=ACCOUNT,
        headers={"Origin": "https://testserver", "Sec-Fetch-Site": "same-origin"},
    )

    assert response.status_code == 200


def test_changes_need_the_csrf_token_of_the_same_session(account_app, sign_in):
    asha = sign_in(account_app, "asha@example.com")
    ravi = sign_in(account_app, "ravi@example.com")

    missing = asha.client.post("/api/auth/logout")
    foreign = asha.client.post("/api/auth/logout", headers=ravi.csrf)
    invalid = asha.client.post(
        "/api/auth/logout", headers={"X-CSRF-Token": "ü".encode()}
    )

    assert [r.status_code for r in (missing, foreign, invalid)] == [403, 403, 403]
    assert asha.client.get("/api/auth/me").status_code == 200


@pytest.mark.parametrize(
    "claims",
    [
        {"exp": datetime(2020, 1, 1, tzinfo=UTC)},
        {"secret": "another-secret-that-is-long-enough!!"},
        {"iss": "someone-else"},
        {"ver": 2},
        {"sub": str(uuid.uuid4())},
        {"sub": "not-an-id"},
    ],
    ids=["expired", "forged", "issuer", "version", "unknown-user", "bad-id"],
)
def test_invalid_tokens_are_rejected(account_app, sign_in, claims):
    user = sign_in(account_app, "asha@example.com")
    valid = with_cookie(account_app, make_token(user.user_id))
    assert valid.get("/api/auth/me").status_code == 200

    client = with_cookie(account_app, make_token(user.user_id, **claims))

    assert client.get("/api/auth/me").status_code == 401


def test_unsigned_and_malformed_tokens_are_rejected(account_app, sign_in):
    user = sign_in(account_app, "asha@example.com")
    claims = jwt.decode(make_token(user.user_id), options={"verify_signature": False})

    for token in (jwt.encode(claims, None, algorithm="none"), "a.b.c", "x"):
        client = with_cookie(account_app, token)
        assert client.get("/api/auth/me").status_code == 401


def test_signing_out_ends_copied_sessions(account_app, sign_in):
    user = sign_in(account_app, "asha@example.com")
    stolen = with_cookie(account_app, user.client.cookies[SESSION_COOKIE])

    user.client.post("/api/auth/logout", headers=user.csrf)

    assert stolen.get("/api/auth/me").status_code == 401


def test_a_role_in_the_token_is_ignored(account_app, sign_in):
    user = sign_in(account_app, "asha@example.com")
    client = with_cookie(account_app, make_token(user.user_id, role="ADMIN"))

    assert client.get("/api/admin/jobs").status_code == 403


def test_losing_the_admin_role_applies_to_open_sessions(account_app, sign_in, engine):
    admin = sign_in(account_app, "asha@example.com", Role.ADMIN)
    assert admin.client.get("/api/admin/jobs").status_code == 200

    with engine.begin() as connection:
        connection.execute(update(User).values(role=Role.USER))

    assert admin.client.get("/api/admin/jobs").status_code == 403


def test_accounts_are_optional():
    from rolefit.main import app

    client = TestClient(app)

    assert client.post("/api/auth/login", json=ACCOUNT).status_code == 503
    assert client.get("/api/jobs").status_code == 503
    assert client.get("/screen").status_code == 200


def test_tokens_expire_after_the_configured_time():
    from pydantic import SecretStr

    tokens = SessionTokens(SecretStr(JWT_SECRET), timedelta(seconds=-1))

    assert tokens.read(tokens.issue(uuid.uuid4(), 1)[0]) is None
