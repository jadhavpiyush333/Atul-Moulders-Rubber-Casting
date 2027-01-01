from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


PLACEHOLDER_MARKERS = (
    "CHANGE_ME",
    "ROTATE_",
    "REGENERATE_",
    "REPLACE_",
    "REPLACED_",
    "YOUR_",
    "TBD",
    "PLACEHOLDER",
)


def is_placeholder(value: str) -> bool:
    normalized = value.strip()
    if not normalized:
        return True
    upper = normalized.upper()
    return any(marker in upper for marker in PLACEHOLDER_MARKERS)


def normalize_async_database_url(database_url: str) -> str:
    if database_url.lower().startswith("postgresql://"):
        return "postgresql+asyncpg://" + database_url[len("postgresql://"):]
    if database_url.lower().startswith("postgres://"):
        return "postgresql+asyncpg://" + database_url[len("postgres://"):]
    return database_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
        extra="ignore",
    )

    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_NAME: str = "Atul Molders and Rubber Casting API"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    DATABASE_URL: SecretStr = SecretStr("sqlite+aiosqlite:///./atul_molders_dev.db")

    JWT_SECRET_KEY: SecretStr = SecretStr("")
    JWT_ISSUER: str = "atul-molders-api"
    JWT_CUSTOMER_AUDIENCE: str = ""
    JWT_OWNER_AUDIENCE: str = ""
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
    OTP_IP_RATE_LIMIT_PER_HOUR: int = 20
    REGISTRATION_RATE_LIMIT_PER_HOUR: int = 10
    REGISTRATION_IP_RATE_LIMIT_PER_HOUR: int = 30
    OTP_HMAC_SECRET: SecretStr = SecretStr("")

    MSG91_AUTHKEY: SecretStr = SecretStr("")
    MSG91_WIDGET_ID: str = ""
    MSG91_TOKEN_AUTH: SecretStr = SecretStr("")

    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: SecretStr = SecretStr("")
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CUSTOMER_APP_ID: str = ""
    FIREBASE_SHOP_APP_ID: str = ""
    FIREBASE_ADMIN_CREDENTIALS_PATH: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = ""

    STORAGE_BACKEND: Literal["local_private", "supabase_private"] = "local_private"
    LOCAL_STORAGE_ROOT: str = "./local_storage"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

    OWNER_MAX_FAILED_LOGINS: int = 5
    OWNER_LOCKOUT_MINUTES: int = 15

    @field_validator("JWT_SECRET_KEY", "OTP_HMAC_SECRET")
    @classmethod
    def check_secret_value(cls, v: SecretStr, info) -> SecretStr:
        value = v.get_secret_value().strip()
        if not value:
            raise ValueError(f"{info.field_name} is required.")
        if len(value) < 32:
            raise ValueError(f"{info.field_name} must be at least 32 characters long.")
        if is_placeholder(value):
            raise ValueError(f"{info.field_name} must not contain placeholder text.")
        return v

    @model_validator(mode="after")
    def enforce_non_dev_safety(self) -> "Settings":
        jwt_secret = self.JWT_SECRET_KEY.get_secret_value()
        otp_hmac_secret = self.OTP_HMAC_SECRET.get_secret_value()
        if jwt_secret == otp_hmac_secret:
            raise ValueError("JWT_SECRET_KEY and OTP_HMAC_SECRET must be different.")
        database_url = self.DATABASE_URL.get_secret_value().strip()
        msg91_authkey = self.MSG91_AUTHKEY.get_secret_value().strip()
        if self.OTP_PROVIDER == "msg91":
            missing = []
            if is_placeholder(msg91_authkey):
                missing.append("MSG91_AUTHKEY")
            if is_placeholder(self.MSG91_WIDGET_ID):
                missing.append("MSG91_WIDGET_ID")
            token_auth = self.MSG91_TOKEN_AUTH.get_secret_value().strip()
            if is_placeholder(token_auth):
                missing.append("MSG91_TOKEN_AUTH")
            if missing:
                raise ValueError(f"Valid configuration is required for MSG91: {', '.join(missing)}.")

        if database_url.lower().startswith(
            ("postgresql://", "postgresql+asyncpg://", "postgres://")
        ) and self.APP_ENV in ("development", "staging", "production") and is_placeholder(database_url):
            raise ValueError("A valid PostgreSQL DATABASE_URL is required for live connections.")

        if self.STORAGE_BACKEND == "supabase_private" and self.APP_ENV in (
            "development",
            "staging",
            "production",
        ):
            missing = []
            if is_placeholder(self.SUPABASE_URL):
                missing.append("SUPABASE_URL")
            if is_placeholder(self.SUPABASE_PUBLISHABLE_KEY):
                missing.append("SUPABASE_PUBLISHABLE_KEY")
            if is_placeholder(self.SUPABASE_SERVICE_ROLE_KEY.get_secret_value()):
                missing.append("SUPABASE_SERVICE_ROLE_KEY")
            if missing:
                raise ValueError(
                    f"Valid configuration is required for Supabase Storage: {', '.join(missing)}."
                )

        if self.APP_ENV in ("staging", "production"):
            if "sqlite" in database_url.lower():
                raise ValueError("SQLite is forbidden in staging and production environments.")
            if is_placeholder(self.JWT_SECRET_KEY.get_secret_value()):
                raise ValueError("Default CHANGE_ME secrets are forbidden in staging and production.")
            if is_placeholder(self.OTP_HMAC_SECRET.get_secret_value()):
                raise ValueError("Default CHANGE_ME secrets are forbidden in staging and production.")
            if self.OTP_PROVIDER == "dev_local_sink":
                raise ValueError("dev_local_sink OTP provider is forbidden in staging and production.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(_env_file=REPOSITORY_ROOT / ".env")
