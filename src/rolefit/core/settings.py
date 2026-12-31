from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    rate_limit_per_minute: int = Field(default=30, ge=1)
    # Number of trusted proxies that append to X-Forwarded-For. Zero ignores the
    # header, because clients can send any value they like.
    trusted_proxy_hops: int = Field(default=0, ge=0)
