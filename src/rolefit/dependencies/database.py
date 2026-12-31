from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from rolefit.core.exceptions import ServiceUnavailableError


def get_session(request: Request) -> Iterator[Session]:
    if request.app.state.accounts is None:
        raise ServiceUnavailableError("Accounts are not available on this server.")
    with Session(request.app.state.accounts.engine) as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session)]
