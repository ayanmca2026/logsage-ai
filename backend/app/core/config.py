"""Application configuration loaded from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


def _resolve_env_files() -> tuple[str, ...]:
    candidates = [REPO_ROOT / ".env", BACKEND_DIR / ".env"]
    return tuple(str(path) for path in candidates if path.exists())


_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    """Typed application settings backed by environment variables."""

    model_config = SettingsConfigDict(
        env_file=_resolve_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "LogSage AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = Field(default="development", validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"))
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Security
    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://logsage:logsage_dev@localhost:5432/logsage_db"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Storage paths (if STORAGE_DIR is set, uploads/reports/faiss_index default under it)
    STORAGE_DIR: str = ""
    UPLOAD_DIR: str = "backend/storage/uploads"
    REPORT_DIR: str = "backend/storage/reports"
    FAISS_INDEX_DIR: str = "backend/storage/faiss_index"
    MAX_UPLOAD_SIZE_MB: int = 25

    # ML Model Artifacts
    ML_MODEL_PATH: str = "ml/models/isolation_forest.joblib"
    ML_SCALER_PATH: str = "ml/models/scaler.joblib"
    ML_METADATA_PATH: str = "ml/models/model_metadata.json"

    # RAG & LLM Configuration
    KNOWLEDGE_BASE_DIR: str = "backend/knowledge_base"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    LLM_PROVIDER: str = "disabled"  # disabled | openai | openai_compatible | gemini
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str = ""
    LLM_TIMEOUT_SECONDS: int = 30

    # Rate Limiting
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_EXPLAIN_PER_MINUTE: int = 15

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str | None) -> str:
        if not value:
            return "postgresql+psycopg2://logsage:logsage_dev@localhost:5432/logsage_db"
        url = value.strip().strip('"').strip("'")
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def validate_secret_key(cls, value: str | None) -> str:
        if value and value.strip() and "replace-with" not in value:
            return value.strip()
        return ""

    @property
    def effective_secret_key(self) -> str:
        """Return configured secret key, or ephemeral dev key outside production."""
        if self.SECRET_KEY:
            return self.SECRET_KEY
        if self.ENVIRONMENT.lower() == "production":
            raise RuntimeError("SECRET_KEY environment variable must be configured in production.")
        return _EPHEMERAL_DEV_SECRET

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        if self.ENVIRONMENT.lower() == "production":
            # Never permit wildcard CORS when allow_credentials=True in production
            origins = [origin for origin in origins if origin != "*"]
        return origins

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def resolve_path(self, configured_path: str) -> Path:
        """Resolve a configured path against REPO_ROOT or BACKEND_DIR sensibly."""
        path = Path(configured_path)
        if path.is_absolute():
            return path
        repo_candidate = (REPO_ROOT / path).resolve()
        if repo_candidate.exists() or configured_path.startswith(("backend/", "ml/", "datasets/")):
            return repo_candidate
        return (BACKEND_DIR / path).resolve()

    def _storage_subdir(self, configured_path: str, default_rel: str, subdir_name: str) -> Path:
        if self.STORAGE_DIR.strip() and configured_path == default_rel:
            base = self.resolve_path(self.STORAGE_DIR.strip())
            path = base / subdir_name
        else:
            path = self.resolve_path(configured_path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def upload_dir_path(self) -> Path:
        return self._storage_subdir(self.UPLOAD_DIR, "backend/storage/uploads", "uploads")

    @property
    def report_dir_path(self) -> Path:
        return self._storage_subdir(self.REPORT_DIR, "backend/storage/reports", "reports")

    @property
    def faiss_index_dir_path(self) -> Path:
        return self._storage_subdir(self.FAISS_INDEX_DIR, "backend/storage/faiss_index", "faiss_index")

    @property
    def knowledge_base_dir_path(self) -> Path:
        return self.resolve_path(self.KNOWLEDGE_BASE_DIR)

    @property
    def ml_model_path(self) -> Path:
        return self.resolve_path(self.ML_MODEL_PATH)

    @property
    def ml_scaler_path(self) -> Path:
        return self.resolve_path(self.ML_SCALER_PATH)

    @property
    def ml_metadata_path(self) -> Path:
        return self.resolve_path(self.ML_METADATA_PATH)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
