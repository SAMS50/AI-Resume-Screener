from sqlalchemy import Engine, create_engine, make_url


def create_database_engine(url: str) -> Engine:
    parsed = make_url(url)
    # Hosts hand out postgres:// or postgresql:// URLs, which name no driver.
    if parsed.drivername in ("postgres", "postgresql"):
        parsed = parsed.set(drivername="postgresql+psycopg")
    is_postgres = parsed.get_backend_name() == "postgresql"
    # Serverless databases close idle connections, so each one is checked before use.
    return create_engine(
        parsed,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 10} if is_postgres else {},
    )
