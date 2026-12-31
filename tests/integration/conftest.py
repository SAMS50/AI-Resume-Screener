import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from rolefit.core.database import create_database_engine
from rolefit.core.settings import Settings
from rolefit.main import create_app
from rolefit.models import Base, Role
from rolefit.services.accounts import create_user

ROOT = Path(__file__).parents[2]
JWT_SECRET = "test-secret-that-is-long-enough-to-use"
PASSWORD = "correct horse battery"


@dataclass
class SignedIn:
    """A browser session: the cookie jar and the CSRF header of one user."""

    client: TestClient
    csrf: dict[str, str]
    user_id: str


def alembic_config(url: str) -> Config:
    config = Config(ROOT / "alembic.ini")
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def database_url(tmp_path_factory) -> str:
    """TEST_DATABASE_URL in CI, otherwise a temporary SQLite file."""
    default = f"sqlite:///{tmp_path_factory.mktemp('db') / 'test.db'}"
    url = os.environ.get("TEST_DATABASE_URL", default)
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    engine = create_database_engine(database_url)
    yield engine
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    engine.dispose()


@pytest.fixture
def make_account_app(engine: Engine, database_url: str) -> Callable[..., FastAPI]:
    def make(llm_provider=None, **settings) -> FastAPI:
        values = {"database_url": database_url, "jwt_secret": JWT_SECRET} | settings
        app = create_app(Settings(_env_file=None, **values), llm_provider)
        return app

    return make


@pytest.fixture
def account_app(make_account_app) -> FastAPI:
    return make_account_app()


@pytest.fixture
def sign_in(engine: Engine) -> Callable[..., SignedIn]:
    def sign_in(app: FastAPI, email: str, role: Role = Role.USER) -> SignedIn:
        with Session(engine) as session:
            create_user(session, email, PASSWORD, role)
        # Secure cookies are only sent over HTTPS.
        client = TestClient(app, base_url="https://testserver")
        body = client.post(
            "/api/auth/login", json={"email": email, "password": PASSWORD}
        ).json()
        return SignedIn(
            client, {"X-CSRF-Token": body["csrf_token"]}, body["user"]["id"]
        )

    return sign_in
