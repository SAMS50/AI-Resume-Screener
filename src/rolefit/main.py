from dataclasses import dataclass, field

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine

from rolefit.core.database import create_database_engine
from rolefit.core.error_handlers import register_error_handlers
from rolefit.core.limits import MAX_REQUEST_BYTES
from rolefit.core.logging import configure_logging
from rolefit.core.security import SessionTokens
from rolefit.core.settings import Settings
from rolefit.dao.ai_usage import DatabaseDailyUsage
from rolefit.llm.gemini import GeminiProvider
from rolefit.llm.provider import LLMProvider
from rolefit.llm.usage import InMemoryDailyUsage
from rolefit.middlewares.request_context import RequestContextMiddleware
from rolefit.middlewares.request_limits import (
    RateLimitMiddleware,
    RequestSizeMiddleware,
)
from rolefit.middlewares.security_headers import SecurityHeadersMiddleware
from rolefit.routes import auth, health, jobs, pages, screening
from rolefit.services.accounts import SignInLimiter
from rolefit.services.ai_analysis import AIAnalyzer


@dataclass(frozen=True)
class Accounts:
    engine: Engine
    tokens: SessionTokens
    cookie_secure: bool
    trusted_proxy_hops: int
    sign_in_limiter: SignInLimiter = field(default_factory=SignInLimiter)


def create_app(settings: Settings, llm_provider: LLMProvider | None = None) -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(
        title="RoleFit",
        version="1.2.0",
        description="Estimates how relevant a resume is to a job description.",
    )
    accounts = _create_accounts(settings)
    app.state.accounts = accounts
    app.state.ai_analyzer = _create_ai_analyzer(settings, accounts, llm_provider)
    app.mount("/static", StaticFiles(directory=pages.STATIC_DIR), name="static")
    app.include_router(pages.router)
    app.include_router(health.router)
    app.include_router(screening.router)
    app.include_router(auth.router)
    app.include_router(jobs.router)
    app.include_router(jobs.admin_router)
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


def _create_accounts(settings: Settings) -> Accounts | None:
    if not settings.has_accounts:
        return None
    return Accounts(
        engine=create_database_engine(settings.database_url.get_secret_value()),
        tokens=SessionTokens(settings.jwt_secret, settings.session_lifetime),
        cookie_secure=settings.cookie_secure,
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )


def _create_ai_analyzer(
    settings: Settings, accounts: Accounts | None, provider: LLMProvider | None
) -> AIAnalyzer | None:
    if provider is None and settings.can_use_gemini:
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    if provider is None:
        return None
    limit = settings.ai_daily_limit
    usage = (
        DatabaseDailyUsage(accounts.engine, limit)
        if accounts
        else InMemoryDailyUsage(limit)
    )
    return AIAnalyzer(provider, usage)


app = create_app(Settings())
