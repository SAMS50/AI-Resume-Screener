from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from rolefit.core.rate_limit import SlidingWindowLimiter

TOO_LARGE = "The request is too large. PDFs can be up to 5 MB."


class RequestSizeMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self._app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdecimal() and int(declared) > self._max_bytes:
            response = JSONResponse({"detail": TOO_LARGE}, status_code=413)
            await response(scope, receive, send)
            return

        received = 0

        async def receive_within_limit() -> Message:
            # Chunked requests declare no length, so the body is counted as well.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self._max_bytes:
                raise HTTPException(413, TOO_LARGE)
            return message

        await self._app(scope, receive_within_limit, send)


class RateLimitMiddleware:
    """Limits calls to the API per client address."""

    def __init__(
        self, app: ASGIApp, requests_per_minute: int, trusted_proxy_hops: int
    ) -> None:
        self._app = app
        self._limiter = SlidingWindowLimiter(requests_per_minute)
        self._trusted_proxy_hops = trusted_proxy_hops

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            client = get_client_address(scope, self._trusted_proxy_hops)
            if wait_seconds := self._limiter.hit(client):
                response = JSONResponse(
                    {"detail": "Too many requests. Wait a moment and try again."},
                    status_code=429,
                    headers={"Retry-After": str(wait_seconds)},
                )
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)


def get_client_address(scope: Scope, trusted_proxy_hops: int) -> str:
    if trusted_proxy_hops:
        forwarded = ",".join(Headers(scope=scope).getlist("x-forwarded-for"))
        addresses = [address.strip() for address in forwarded.split(",")]
        # Each proxy appends the address it saw, so only the last ones are reliable.
        if forwarded and len(addresses) >= trusted_proxy_hops:
            return addresses[-trusted_proxy_hops]
    client = scope.get("client")
    return client[0] if client else "unknown"
