import os
import warnings

from pydantic import model_validator
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Supports two deployment modes:
      - Desktop:  SQLite + local Ollama + localhost frontend
      - Cloud:    PostgreSQL + cloud AI provider + Vercel frontend

    The mode is selected via the ENVIRONMENT variable.
    """

    # ── Environment ──────────────────────────────────────────────
    ENVIRONMENT: str = "development"  # "development" or "production"

    # ── CORS ─────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]

    # Frontend URL (used for CORS in production)
    FRONTEND_URL: str = "http://localhost:5173"

    # ── Database ─────────────────────────────────────────────────
    # Desktop:  sqlite+aiosqlite:///./nativemind.db
    # Cloud:    postgresql+asyncpg://user:pass@host/dbname
    DATABASE_URL: str = "sqlite+aiosqlite:///./nativemind.db"

    # ── AI Provider ──────────────────────────────────────────────
    # "ollama" = local Ollama (desktop mode)
    # "cloud"  = cloud AI provider (cloud mode)
    AI_PROVIDER: str = "ollama"

    # Cloud AI settings (used when AI_PROVIDER=cloud)
    CLOUD_AI_API_KEY: str = ""
    CLOUD_AI_BASE_URL: str = ""  # e.g. OpenAI-compatible endpoint
    CLOUD_AI_MODEL: str = "gpt-4o-mini"
    CLOUD_AI_VISION_MODEL: str = "gpt-4o-mini"

    # ── Ollama (desktop mode) ────────────────────────────────────
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEFAULT_MODEL: str = "qwen3:8b"
    VISION_MODEL: str = "qwen3-vl:4b"
    OLLAMA_NUM_CTX: int = 16384  # Model context window size

    # Model-specific context limits (tokens)
    QWEN3_CONTEXT_LIMIT: int = 8192
    QWEN3_VL_CONTEXT_LIMIT: int = 4096
    CONTEXT_OUTPUT_RESERVE: int = 1024

    # ── Rate limiting ────────────────────────────────────────────
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 10
    RATE_LIMIT_SIGNUP_PER_MINUTE: int = 5
    RATE_LIMIT_CHAT_PER_MINUTE: int = 30

    # Legacy alias
    @property
    def OLLAMA_MODEL(self) -> str:
        return self.DEFAULT_MODEL

    # ── File upload ──────────────────────────────────────────────
    MAX_UPLOAD_SIZE_MB: int = 20
    ALLOWED_IMAGE_TYPES: list[str] = ["image/png", "image/jpeg", "image/webp", "image/gif"]
    ALLOWED_DOCUMENT_TYPES: list[str] = ["application/pdf"]

    # ── Storage ──────────────────────────────────────────────────
    # "local" = filesystem (desktop)
    # "s3"    = S3-compatible cloud storage (cloud, future)
    STORAGE_PROVIDER: str = "local"
    STORAGE_DIR: str = os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend", "storage")

    # ── JWT ──────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "nativemind-dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    model_config = {"env_file": ".env", "extra": "ignore"}

    @model_validator(mode="after")
    def _validate_production_settings(self) -> "Settings":
        """Validate settings for production environment."""
        if self.ENVIRONMENT == "production":
            # Reject default JWT secret in production
            if self.JWT_SECRET_KEY == "nativemind-dev-secret-change-in-production":
                raise ValueError(
                    "JWT_SECRET_KEY must be changed from the default in production! "
                    "Set a strong, unique secret in your .env file."
                )
            # Ensure database isn't using SQLite in production
            if "sqlite" in self.DATABASE_URL.lower():
                warnings.warn(
                    "SQLite is not recommended for production. Consider using PostgreSQL.",
                    UserWarning,
                    stacklevel=2,
                )
            # Validate cloud AI settings
            if self.AI_PROVIDER == "cloud":
                if not self.CLOUD_AI_API_KEY:
                    raise ValueError(
                        "CLOUD_AI_API_KEY is required when AI_PROVIDER=cloud!"
                    )
        return self

    @model_validator(mode="after")
    def _ensure_cors_origins(self) -> "Settings":
        """In development: guarantee localhost origins are always present.
        In production: use only explicitly configured origins."""
        if self.ENVIRONMENT == "development":
            required = {
                "http://localhost:5173",
                "http://localhost:3000",
                "http://127.0.0.1:5173",
                "http://127.0.0.1:3000",
            }
            existing = set(self.CORS_ORIGINS)
            self.CORS_ORIGINS = list(existing | required)
        return self


settings = Settings()
