from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from rolefit.core.exceptions import AppError

# Clients of this endpoint may rely on the default FastAPI validation errors.
LEGACY_PATH = "/api/analyze"


def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    return JSONResponse(
        {"detail": str(error)}, error.status_code, headers=error.headers
    )


def handle_database_error(request: Request, error: OperationalError) -> JSONResponse:
    return JSONResponse({"detail": "The database is not available. Try again."}, 503)


async def handle_validation_error(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    if request.url.path == LEGACY_PATH:
        return await request_validation_exception_handler(request, error)
    # Names the fields only, so submitted values are never echoed back.
    fields = sorted({str(item["loc"][-1]) for item in error.errors()})
    return JSONResponse({"detail": f"Invalid value for: {', '.join(fields)}."}, 422)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(OperationalError, handle_database_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
