from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), extra="ignore")

    environment: str = "local"
    database_url: str = "postgresql+asyncpg://dgs:dgs@localhost:5432/dgs"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = Field(default="dev-only-change-me-not-for-production-use", min_length=8)
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cors_origins: str = "http://localhost:3000"
    booking_hold_minutes: int = 10
    approval_hold_hours: int = 24  # how long an admin-approved request waits for payment
    cookie_domain: str = ""  # e.g. .example.com when web and API are on sibling subdomains
    default_advance_percent: int = 30
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "auto"
    media_cdn_url: str = ""
    instagram_access_token: str = ""  # bootstrap only; the rotating token lives in the DB
    instagram_api_base: str = "https://graph.instagram.com"
    instagram_api_version: str = ""  # e.g. v23.0; empty = unversioned (latest)
    instagram_sync_limit: int = 12
    instagram_token_encryption_key: str = ""  # Fernet key; default derives from JWT_SECRET
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    agent_api_keys: str = ""
    sentry_dsn: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def agent_keys(self) -> set[str]:
        return {k.strip() for k in self.agent_api_keys.split(",") if k.strip()}

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.jwt_secret == "dev-only-change-me-not-for-production-use":
        raise RuntimeError("JWT_SECRET must be set in production")
    return s
