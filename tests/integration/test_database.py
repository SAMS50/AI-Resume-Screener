from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from alembic import command
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from rolefit import cli
from rolefit.core.database import create_database_engine
from rolefit.dao.ai_usage import DatabaseDailyUsage
from rolefit.dao.users import UserDAO
from rolefit.models import Role, User
from rolefit.services.accounts import create_user
from tests.integration.conftest import JWT_SECRET, PASSWORD, alembic_config


def test_migrations_match_the_models(database_url):
    command.check(alembic_config(database_url))


def test_migrations_can_be_reversed(tmp_path):
    config = alembic_config(f"sqlite:///{tmp_path / 'reversible.db'}")

    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_hosted_database_urls_use_the_installed_driver(scheme):
    engine = create_database_engine(f"{scheme}://user:secret@db.example.com/app")

    assert engine.url.drivername == "postgresql+psycopg"
    assert "secret" not in repr(engine)


def test_database_rejects_unknown_roles(engine):
    with Session(engine) as session:
        session.add(User(email="a@example.com", password_hash="x", role="OWNER"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_daily_limit_holds_for_parallel_requests(engine):
    usage = DatabaseDailyUsage(engine, limit=5)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: usage.reserve(), range(20)))

    assert results.count(True) == 5


def test_daily_limit_survives_a_restart_and_resets_the_next_day(engine):
    day = date(2027, 1, 1)
    first = DatabaseDailyUsage(engine, limit=1, today=lambda: day)
    restarted = DatabaseDailyUsage(engine, limit=1, today=lambda: day)

    assert first.reserve()
    assert not restarted.reserve()
    day = date(2027, 1, 2)
    assert restarted.reserve()


def test_zero_limit_blocks_every_analysis(engine):
    assert not DatabaseDailyUsage(engine, limit=0).reserve()


@pytest.fixture
def run_cli(database_url, engine, monkeypatch):
    def run(email: str, *passwords: str) -> None:
        answers = iter(passwords)
        monkeypatch.setenv("DATABASE_URL", database_url)
        monkeypatch.setenv("JWT_SECRET", JWT_SECRET)
        monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(answers))
        cli.main(["create-admin", email])

    return run


def test_cli_creates_an_admin(run_cli, engine, capsys):
    run_cli("Admin@example.com", PASSWORD, PASSWORD)

    with Session(engine) as session:
        assert UserDAO(session).get_by_email("admin@example.com").role == Role.ADMIN
    assert PASSWORD not in capsys.readouterr().out


def test_cli_never_promotes_an_existing_account(run_cli, engine):
    with Session(engine) as session:
        create_user(session, "asha@example.com", PASSWORD)

    with pytest.raises(SystemExit, match="already exists"):
        run_cli("asha@example.com", PASSWORD, PASSWORD)
    with Session(engine) as session:
        assert UserDAO(session).get_by_email("asha@example.com").role == Role.USER


@pytest.mark.parametrize(
    ("email", "passwords", "message"),
    [
        ("admin@example.com", (PASSWORD, "different"), "do not match"),
        ("admin@example.com", ("short", "short"), "password"),
        ("admin", (PASSWORD, PASSWORD), "email"),
    ],
)
def test_cli_rejects_invalid_input(run_cli, email, passwords, message):
    with pytest.raises(SystemExit, match=message):
        run_cli(email, *passwords)


def test_cli_needs_a_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")

    with pytest.raises(SystemExit, match="DATABASE_URL"):
        cli.main(["create-admin", "admin@example.com"])
