"""Application settings, loaded from environment variables (12-factor style)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "TrustLens AI"
    ENV: str = "development"

    # --- Database: SQLite locally, Postgres in production (e.g. Neon / Render) ---
    DATABASE_URL: str = "sqlite:///./trustlens.db"

    # --- LLM (optional). Without a key the platform runs in deterministic offline mode ---
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    USE_EMBEDDINGS: bool = True
    LLM_TIMEOUT_SECONDS: int = 30

    # --- Auth ---
    SECRET_KEY: str = "change-me-in-production-please-32-bytes-min"
    ACCESS_TOKEN_MINUTES: int = 60 * 12
    ADMIN_EMAIL: str = "reviewer@trustlens.dev"
    ADMIN_PASSWORD: str = "TrustLens@2026"

    # --- Decision routing thresholds (risk score 0-100) ---
    AUTO_APPROVE_BELOW: int = 30
    AUTO_REJECT_AT_OR_ABOVE: int = 80
    MIN_CONFIDENCE_FOR_AUTOMATION: int = 70

    # --- Guard rails ---
    MAX_IMAGE_MB: int = 5
    MAX_BATCH_ROWS: int = 100
    RATE_LIMIT_PER_MINUTE: int = 20
    CORS_ORIGINS: str = "*"

    # --- Frontend build served by FastAPI (single-container deploy) ---
    FRONTEND_DIST: str = "../frontend/dist"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.GEMINI_API_KEY)

    @property
    def sqlalchemy_url(self) -> str:
        # Render/Heroku hand out postgres:// URLs; SQLAlchemy wants postgresql+psycopg://
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
