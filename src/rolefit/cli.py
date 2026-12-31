"""Administrative commands. Run with: python -m rolefit.cli create-admin EMAIL"""

import argparse
import getpass

from pydantic import ValidationError
from sqlalchemy.orm import Session

from rolefit.core.database import create_database_engine
from rolefit.core.exceptions import AppError
from rolefit.core.settings import Settings
from rolefit.models import Role
from rolefit.schemas.accounts import Registration
from rolefit.services.accounts import create_user


def create_admin(email: str, password: str, database_url: str) -> None:
    """Create a new admin.

    Existing accounts are never promoted, because anyone could have registered the
    address before.
    """
    registration = Registration(email=email, password=password)
    engine = create_database_engine(database_url)
    with Session(engine) as session:
        create_user(session, registration.email, registration.password, Role.ADMIN)
    engine.dispose()


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="rolefit.cli")
    commands = parser.add_subparsers(required=True)
    command = commands.add_parser("create-admin", help="create an administrator")
    command.add_argument("email")
    email = parser.parse_args(arguments).email

    settings = Settings()
    if not settings.has_accounts:
        raise SystemExit("Set DATABASE_URL first.")
    # The password is never an argument, as those end up in the shell history.
    password = getpass.getpass("Password (at least 12 characters): ")
    if password != getpass.getpass("Repeat the password: "):
        raise SystemExit("The passwords do not match.")
    try:
        create_admin(email, password, settings.database_url.get_secret_value())
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]) for item in error.errors())
        raise SystemExit(f"Invalid value for: {fields}.") from None
    except AppError as error:
        raise SystemExit(str(error)) from None
    print("The administrator was created.")


if __name__ == "__main__":
    main()
