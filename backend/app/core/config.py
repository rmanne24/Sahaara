"""Application configuration, loaded from environment variables.

Every external integration is optional. When a credential is absent the service
falls back to a clearly labelled demo adapter instead of failing.
"""
from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = (
    Path("/tmp/sahaara-storage") if os.environ.get("VERCEL") else BASE_DIR / "storage"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    APP_NAME: str = "Sahaara"
    APP_ENV: str = "development"
    API_PREFIX: str = "/api"

    # --- storage / database -------------------------------------------------
    # PostgreSQL in production, e.g.
    #   postgresql+psycopg://sahaara:secret@localhost:5432/sahaara
    # SQLite is the default so the demo runs with zero infrastructure.
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'sahaara.db').as_posix()}"
    STORAGE_DIR: Path = DEFAULT_STORAGE_DIR
    BLOB_READ_WRITE_TOKEN: str | None = None
    ALLOW_DEMO_RESET: bool = False
    MAX_UPLOAD_BYTES: int = 4 * 1024 * 1024 if os.environ.get("VERCEL") else 10 * 1024 * 1024
    ALLOWED_MIME_TYPES: tuple[str, ...] = (
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/jpg",
    )
    ALLOWED_EXTENSIONS: tuple[str, ...] = (".pdf", ".png", ".jpg", ".jpeg")

    # --- auth ---------------------------------------------------------------
    SECRET_KEY: str = "sahaara-demo-secret-change-me-in-production"
    ACCESS_TOKEN_TTL_MINUTES: int = 60 * 12

    # --- Google sign-in (optional) ------------------------------------------
    # Public OAuth client id from Google Cloud Console. The browser receives an
    # ID token from Google Identity Services and the API verifies its audience
    # against this value. No client secret is used or stored.
    GOOGLE_CLIENT_ID: str | None = None

    # --- SIE (Superlinked Inference Engine) ---------------------------------
    SIE_API_KEY: str | None = None
    SIE_BASE_URL: str = "https://api.superlinked.com"
    SIE_EMBEDDING_MODEL: str = "BAAI/bge-m3"
    SIE_RERANK_MODEL: str = "BAAI/bge-reranker-v2-m3"
    SIE_EXTRACT_MODEL: str = "urchade/gliner_multi-v2.1"
    SIE_TIMEOUT_SECONDS: float = 20.0

    # --- LLM ----------------------------------------------------------------
    LLM_PROVIDER: str = "auto"  # auto | openai | demo
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: float = 30.0

    # --- speech to text -----------------------------------------------------
    STT_PROVIDER: str = "auto"  # auto | sie | openai | demo
    STT_MODEL: str = "whisper-1"

    # --- OCR ----------------------------------------------------------------
    OCR_PROVIDER: str = "auto"  # auto | tesseract | demo

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalise_database_url(cls, value: str) -> str:
        """Managed hosts hand out `postgres://` URLs; psycopg 3 needs its own scheme."""
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value.removeprefix("postgres://")
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def cors_allow_credentials(self) -> bool:
        origins = self.cors_origin_list
        return bool(origins) and "*" not in origins

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
