from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPOSITORY_ROOT / ".env", REPOSITORY_ROOT / ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_NAME: str = "Atul Molders and Rubber Casting API"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    DATABASE_URL: str = "sqlite+aiosqlite:///./atul_molders_dev.db"

    JWT_SECRET_KEY: str = "CHANGE_ME_DEV_ONLY_MIN_32_CHARS_SECRET_KEY"
    JWT_ISSUER: str = "atul-molders-api"
    JWT_ACCESS_TOKEN_MINUTES: int = 30
    JWT_REFRESH_TOKEN_DAYS: int = 14

    CUSTOMER_APP_ID: str = "com.atulmolders.customer"
    SHOP_APP_ID: str = "com.atulmolders.shop"
    ENFORCE_APP_CLIENT_HEADER: bool = True

    OTP_PROVIDER: Literal["dev_local_sink", "msg91"] = "dev_local_sink"
    OTP_TTL_SECONDS: int = 300
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RATE_LIMIT_PER_HOUR: int = 5
    OTP_HMAC_SECRET: str = "CHANGE_ME_DEV_ONLY_OTP_HMAC_SECRET"

    MSG91_AUTHKEY: str = ""
    MSG91_WIDGET_ID: str = ""
    MSG91_TOKEN_AUTH: str = ""

    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CUSTOMER_APP_ID: str = ""
    FIREBASE_SHOP_APP_ID: str = ""
    FIREBASE_ADMIN_CREDENTIALS_PATH: str = ""

    STORAGE_BACKEND: Literal["local_private", "supabase_private"] = "local_private"
    LOCAL_STORAGE_ROOT: str = "./local_storage"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

    OWNER_MAX_FAILED_LOGINS: int = 5
    OWNER_LOCKOUT_MINUTES: int = 15

    @field_validator("JWT_SECRET_KEY", "OTP_HMAC_SECRET")
    @classmethod
    def check_secret_length(cls, v: str) -> str:
        if len(v.strip()) < 32:
            raise ValueError("Secret keys must be at least 32 characters long.")
        return v

    @model_validator(mode="after")
    def enforce_non_dev_safety(self) -> "Settings":
        if self.APP_ENV in ("staging", "production"):
            if "sqlite" in self.DATABASE_URL.lower():
                raise ValueError("SQLite is forbidden in staging and production environments.")
            if "CHANGE_ME" in self.JWT_SECRET_KEY or "CHANGE_ME" in self.OTP_HMAC_SECRET:
                raise ValueError("Default CHANGE_ME secrets are forbidden in staging and production.")
            if self.OTP_PROVIDER == "dev_local_sink":
                raise ValueError("dev_local_sink OTP provider is forbidden in staging and production.")
            if self.OTP_PROVIDER == "msg91" and not self.MSG91_AUTHKEY:
                raise ValueError("MSG91_AUTHKEY is required when the MSG91 provider is enabled.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
