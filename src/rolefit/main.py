from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from rolefit.core.database import create_database_engine
from rolefit.core.error_handlers import register_error_handlers
from rolefit.core.limits import MAX_REQUEST_BYTES
from rolefit.core.logging import configure_logging
from rolefit.core.rate_limit import SlidingWindowLimiter
from rolefit.core.settings import Settings
from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.provider import LLMProvider
from rolefit.llm.stored_usage import DatabaseDailyUsage
from rolefit.llm.usage import InMemoryDailyUsage
from rolefit.middlewares.request_context import RequestContextMiddleware
from rolefit.middlewares.request_limits import (
    RateLimitMiddleware,
    RequestSizeMiddleware,
)
from rolefit.middlewares.security_headers import SecurityHeadersMiddleware
from rolefit.routes import health, pages, screening
from rolefit.services.ai_analysis import AIAnalyzer


def create_app(settings: Settings, llm_provider: LLMProvider | None = None) -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(
        title="RoleFit",
        version="1.2.0",
        description="Estimates how relevant a resume is to a job description.",
    )
    app.state.trusted_proxy_hops = settings.trusted_proxy_hops
    app.state.has_stored_usage = settings.has_database
    app.state.ai_analyzer = _create_ai_analyzer(settings, llm_provider)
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


def _create_ai_analyzer(
    settings: Settings, provider: LLMProvider | None
) -> AIAnalyzer | None:
    if provider is None and settings.can_use_gemini:
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    if provider is None:
        return None
    limit = settings.ai_daily_limit
    if settings.has_database:
        engine = create_database_engine(settings.database_url.get_secret_value())
        usage = DatabaseDailyUsage(engine, limit)
    else:
        usage = InMemoryDailyUsage(limit)
    client_limiter = SlidingWindowLimiter(
        settings.ai_daily_limit_per_client, window_seconds=24 * 60 * 60
    )
    return AIAnalyzer(provider, usage, client_limiter)


app = create_app(Settings())
