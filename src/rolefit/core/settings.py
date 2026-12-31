from datetime import timedelta
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    rate_limit_per_minute: int = Field(default=30, ge=1)
    # Number of trusted proxies that append to X-Forwarded-For. Zero ignores the
    # header, because clients can send any value they like.
    trusted_proxy_hops: int = Field(default=0, ge=0)

    # Accounts are off without a database.
    database_url: SecretStr = SecretStr("")
    jwt_secret: SecretStr = SecretStr("")
    session_minutes: int = Field(default=60, ge=5, le=24 * 60)
    # Turn off only for local use over plain HTTP.
    cookie_secure: bool = True

    ai_analysis_enabled: bool = False
    ai_daily_limit: int = Field(default=20, ge=0)
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # An API key does not reveal its billing status. Without billing, Google may use
    # submitted text to improve its products and have people read it.
    gemini_billing_confirmed: bool = False

    @model_validator(mode="after")
    def require_jwt_secret(self) -> Self:
        if self.has_accounts and len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must have at least 32 characters.")
        return self

    @property
    def has_accounts(self) -> bool:
        return bool(self.database_url.get_secret_value())

    @property
    def session_lifetime(self) -> timedelta:
        return timedelta(minutes=self.session_minutes)

    @property
    def can_use_gemini(self) -> bool:
        return (
            self.ai_analysis_enabled
            and self.gemini_billing_confirmed
            and bool(self.gemini_api_key.get_secret_value())
        )
