import logging
import time
import traceback
import uuid

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from rolefit.core.logging import LOGGER_NAME

logger = logging.getLogger(LOGGER_NAME)


class RequestContextMiddleware:
    """Adds a request ID, logs the outcome, and turns crashes into a 500 response.

    Logs hold the route pattern rather than the URL, and never the body, headers or
    client address.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        status: int | None = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                elapsed = 1000 * (time.perf_counter() - started)
                headers["Server-Timing"] = f"app;dur={elapsed:.1f}"
            await send(message)

        try:
            await self._app(scope, receive, send_with_id)
        except Exception as error:
            _log_crash(error, request_id)
            if status is not None:
                raise
            response = JSONResponse(
                {"detail": "Something went wrong. Try again."}, status_code=500
            )
            await response(scope, receive, send_with_id)
        finally:
            route = scope.get("route")
            fields = {
                "request_id": request_id,
                "method": scope["method"],
                "route": getattr(route, "path", None),
                "status": status,
                "duration_ms": round(1000 * (time.perf_counter() - started), 1),
            }
            logger.info("request", extra={"fields": fields})


def _log_crash(error: Exception, request_id: str) -> None:
    # Exception messages can quote user input, so only the type and place are logged.
    frame = traceback.extract_tb(error.__traceback__)[-1]
    fields = {
        "request_id": request_id,
        "error": type(error).__name__,
        "location": f"{frame.filename}:{frame.lineno}",
    }
    logger.error("unhandled error", extra={"fields": fields})
