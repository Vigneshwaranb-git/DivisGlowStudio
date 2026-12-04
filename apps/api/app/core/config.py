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
    totp_encryption_key: str = ""  # encrypts two-step sign-in secrets; required in production
    s3_bucket: str = ""
    s3_private_bucket: str = ""  # private class videos (default: s3_bucket)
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
    site_url: str = "http://localhost:3000"  # used for links in messages
    notify_email_provider: str = "console"  # console | resend
    notify_whatsapp_provider: str = "console"  # console | meta
    notify_max_attempts: int = 5
    # Server-side marketing events (Meta Conversions API). Inert until the Pixel id + token are set.
    analytics_capi_provider: str = "console"  # console | meta
    meta_pixel_id: str = ""
    meta_capi_token: str = ""
    meta_capi_test_event_code: str = ""  # Events Manager > Test events; empty in production
    meta_api_version: str = "v21.0"
    email_from: str = "Divi's Glow Studio <hello@example.com>"
    owner_email: str = ""  # falls back to site setting business.email
    owner_whatsapp: str = ""  # falls back to site setting business.whatsapp
    resend_api_key: str = ""
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_language: str = "en"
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
    if s.is_production and not s.totp_encryption_key:
        raise RuntimeError("TOTP_ENCRYPTION_KEY must be set in production")
    return s
