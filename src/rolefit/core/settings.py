from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    rate_limit_per_minute: int = Field(default=30, ge=1)
    # Number of trusted proxies that append to X-Forwarded-For. Zero ignores the
    # header, because clients can send any value they like.
    trusted_proxy_hops: int = Field(default=0, ge=0)

    ai_analysis_enabled: bool = False
    ai_daily_limit: int = Field(default=20, ge=0)
    ai_daily_limit_per_client: int = Field(default=5, ge=0)
    # Holds the daily count of AI analyses. Without it, AI analysis stays local.
    database_url: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # An API key does not reveal its billing status. Without billing, Google may use
    # submitted text to improve its products and have people read it.
    gemini_billing_confirmed: bool = False

    @property
    def has_database(self) -> bool:
        return bool(self.database_url.get_secret_value())

    @property
    def can_use_gemini(self) -> bool:
        return (
            self.ai_analysis_enabled
            and self.gemini_billing_confirmed
            and bool(self.gemini_api_key.get_secret_value())
        )
