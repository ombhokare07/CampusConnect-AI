from typing import List, Union
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    PROJECT_NAME: str = "CAMPUSCONNECT AI"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "campusconnect-secret-key-development-minimum-32-chars-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:local-development-only@127.0.0.1:5433/campusconnect"

    # AI Provider
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"
    AI_REVIEW_CONFIDENCE_THRESHOLD: float = 0.75
    DUPLICATE_AUTO_MERGE_THRESHOLD: float = 0.85
    DUPLICATE_REVIEW_THRESHOLD: float = 0.72
    DUPLICATE_CANDIDATE_LIMIT: int = 500

    # Ingestion & Security
    ANDROID_COLLECTOR_DEFAULT_SECRET: str = "collector-bootstrap-secret-change-in-prod"
    INITIAL_ADMIN_BOOTSTRAP_SECRET: str = ""
    RATE_LIMIT_REQUESTS: int = 120
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    TRUST_PROXY_HEADERS: bool = False
    DATA_RETENTION_DAYS: int = 365
    AUDIT_LOG_RETENTION_DAYS: int = 730

    # Meta WhatsApp Cloud API Webhook
    WHATSAPP_CLOUD_API_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_WEBHOOK_VERIFY_TOKEN: str = "campusconnect_meta_verify_token"
    WHATSAPP_APP_SECRET: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.ENVIRONMENT.lower() == "production":
            insecure_values = {
                "campusconnect-secret-key-development-minimum-32-chars-long",
                "replace-this-with-a-secure-random-secret-key-in-production",
                "change-this-local-secret-before-production",
            }
            if len(self.SECRET_KEY) < 32 or self.SECRET_KEY in insecure_values:
                raise ValueError("SECRET_KEY must be a unique value of at least 32 characters in production.")
            if self.DATABASE_URL.startswith("sqlite"):
                raise ValueError("Production requires a managed PostgreSQL DATABASE_URL, not SQLite.")
            if "*" in self.cors_origins_list:
                raise ValueError("CORS_ORIGINS must not contain '*' in production.")
            if any(origin.startswith(("http://", "https://localhost", "https://127.0.0.1")) for origin in self.cors_origins_list):
                raise ValueError("CORS_ORIGINS must contain only deployed HTTPS origins in production.")
            if not self.WHATSAPP_APP_SECRET and self.WHATSAPP_CLOUD_API_TOKEN:
                raise ValueError("WHATSAPP_APP_SECRET is required when the WhatsApp Cloud API is configured in production.")
            if self.WHATSAPP_WEBHOOK_VERIFY_TOKEN in {"", "campusconnect_meta_verify_token"}:
                raise ValueError("WHATSAPP_WEBHOOK_VERIFY_TOKEN must be a unique value in production.")
            if self.ANDROID_COLLECTOR_DEFAULT_SECRET in {
                "",
                "collector-bootstrap-secret-change-in-prod",
            }:
                raise ValueError("ANDROID_COLLECTOR_DEFAULT_SECRET must be unique in production.")
        return self


settings = Settings()
