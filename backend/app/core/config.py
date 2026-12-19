from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "PayMind AI"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEPLOYMENT_MODE: Literal["self_hosted", "saas"] = "self_hosted"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Security
    SECRET_KEY: str = "change-me-in-production-use-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    API_KEY_PREFIX: str = "pm_live_"
    WEBHOOK_SIGNING_SECRET: str = "dev-webhook-signing-secret-change-in-prod"
    FRONTEND_URL: str = "http://localhost:3000"

    # SMTP Email (optional — falls back to dev outbox when SMTP_HOST is empty)
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "noreply@paymind.local"
    SMTP_USE_TLS: bool = True

    # PostgreSQL
    POSTGRES_USER: str = "paymind"
    POSTGRES_PASSWORD: str = "paymind_dev_password"
    POSTGRES_DB: str = "paymind"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str | None = None

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None
    REDIS_URL: str | None = None

    # Qdrant
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_API_KEY: str | None = None
    QDRANT_URL: str | None = None

    # AI / LLM (4-variable unified config)
    AI_PROVIDER: Literal["openai", "gemini", "anthropic", "local"] = "local"
    AI_API_KEY: str | None = None
    AI_MODEL: str | None = None
    AI_BASE_URL: str | None = None

    # Optional provider-specific fallbacks
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    ANTHROPIC_API_KEY: str | None = None
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024

    @property
    def effective_ai_api_key(self) -> str | None:
        if self.AI_API_KEY:
            return self.AI_API_KEY
        if self.AI_PROVIDER == "gemini":
            return self.GEMINI_API_KEY
        if self.AI_PROVIDER == "anthropic":
            return self.ANTHROPIC_API_KEY
        if self.AI_PROVIDER == "openai":
            return self.OPENAI_API_KEY
        return None

    @property
    def effective_ai_model(self) -> str:
        if self.AI_MODEL:
            return self.AI_MODEL
        if self.AI_PROVIDER == "gemini":
            return self.GEMINI_MODEL
        if self.AI_PROVIDER == "anthropic":
            return self.ANTHROPIC_MODEL
        return self.OPENAI_MODEL

    # SaaS / Rate Limiting
    RATE_LIMIT_ENABLED: bool | None = None
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120

    @property
    def is_rate_limit_enabled(self) -> bool:
        """Enable rate limiting automatically in saas mode unless overridden."""
        if self.RATE_LIMIT_ENABLED is not None:
            return self.RATE_LIMIT_ENABLED
        return self.DEPLOYMENT_MODE == "saas"

    @property
    def sqlalchemy_database_uri(self) -> str:
        """Return explicit DATABASE_URL or construct one from POSTGRES_* settings."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_connection_url(self) -> str:
        """Return explicit REDIS_URL or construct one from REDIS_* settings."""
        if self.REDIS_URL:
            return self.REDIS_URL
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def qdrant_base_url(self) -> str:
        """Return explicit QDRANT_URL or construct one from QDRANT_* settings."""
        if self.QDRANT_URL:
            return self.QDRANT_URL.rstrip("/")
        return f"http://{self.QDRANT_HOST}:{self.QDRANT_PORT}"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
