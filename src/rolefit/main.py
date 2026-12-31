from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from rolefit.core.error_handlers import register_error_handlers
from rolefit.core.limits import MAX_REQUEST_BYTES
from rolefit.core.logging import configure_logging
from rolefit.core.settings import Settings
from rolefit.middlewares.request_context import RequestContextMiddleware
from rolefit.middlewares.request_limits import (
    RateLimitMiddleware,
    RequestSizeMiddleware,
)
from rolefit.middlewares.security_headers import SecurityHeadersMiddleware
from rolefit.routes import health, pages, screening


def create_app(settings: Settings) -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(
        title="RoleFit",
        version="1.2.0",
        description="Estimates how relevant a resume is to a job description.",
    )
    app.mount("/static", StaticFiles(directory=pages.STATIC_DIR), name="static")
    app.include_router(pages.router)
    app.include_router(health.router)
    app.include_router(screening.router)
    register_error_handlers(app)

    # The middleware added last runs first.
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=settings.rate_limit_per_minute,
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )
    app.add_middleware(RequestSizeMiddleware, max_bytes=MAX_REQUEST_BYTES)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    return app


app = create_app(Settings())
