from alembic import context

from rolefit.core.database import create_database_engine
from rolefit.core.settings import Settings
from rolefit.models import Base


def run_migrations() -> None:
    # Tests pass their own URL. Otherwise DATABASE_URL is used.
    url = context.config.get_main_option("sqlalchemy.url")
    url = url or Settings().database_url.get_secret_value()
    if not url:
        raise SystemExit("Set DATABASE_URL before running migrations.")
    engine = create_database_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
