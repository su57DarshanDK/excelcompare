"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import FrozenSet, List, Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_SQLITE_URL = f"sqlite:///{(BACKEND_ROOT / 'data' / 'excelcompare.db').as_posix()}"


def normalize_database_url(raw_url: str) -> str:
    """Normalize Postgres/SQLite connection strings for SQLAlchemy + psycopg."""
    cleaned = raw_url.strip()
    if not cleaned:
        return _DEFAULT_SQLITE_URL
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Typed runtime settings for the EXCELCOMPARE backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = Field(default="EXCELCOMPARE")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    log_level: str = Field(default="INFO")

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )

    # Accepts standard DATABASE_URL or Vercel / Neon Marketplace Postgres variables.
    database_url: str = Field(
        default=_DEFAULT_SQLITE_URL,
        validation_alias=AliasChoices(
            "database_url",
            "DATABASE_URL",
            "POSTGRES_URL",
            "POSTGRES_PRISMA_URL",
            "POSTGRES_URL_NON_POOLING",
        ),
    )

    # Private Vercel Blob storage credentials (production)
    blob_read_write_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("blob_read_write_token", "BLOB_READ_WRITE_TOKEN"),
    )
    direct_blob_upload_threshold_mb: int = Field(default=4, ge=1, le=20)
    enable_direct_blob_upload: Optional[bool] = Field(default=None)

    # Vercel platform environment hints
    vercel: Optional[str] = Field(default=None, validation_alias=AliasChoices("vercel", "VERCEL"))
    vercel_url: Optional[str] = Field(
        default=None, validation_alias=AliasChoices("vercel_url", "VERCEL_URL")
    )
    vercel_branch_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("vercel_branch_url", "VERCEL_BRANCH_URL"),
    )
    vercel_project_production_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "vercel_project_production_url", "VERCEL_PROJECT_PRODUCTION_URL"
        ),
    )

    max_upload_size_mb: int = Field(default=25, ge=1, le=250)
    allowed_excel_extensions: str = Field(default=".xlsx,.xls")
    temp_upload_dir: str = Field(
        default=(
            "/tmp/excelcompare_uploads"
            if os.getenv("VERCEL")
            else str(BACKEND_ROOT / "tmp" / "excelcompare_uploads")
        )
    )
    temp_file_ttl_seconds: int = Field(default=900, ge=60, le=86400)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return normalized

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"development", "test", "staging", "production"}
        if normalized not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {sorted(allowed)}")
        return normalized

    @property
    def is_vercel(self) -> bool:
        return bool(self.vercel and str(self.vercel).strip().lower() not in {"0", "false", ""})

    @property
    def resolved_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def database_engine_name(self) -> str:
        db_url = self.resolved_database_url
        if db_url.startswith("postgresql"):
            return "postgresql"
        if db_url.startswith("sqlite"):
            return "sqlite"
        return db_url.split(":", 1)[0] or "unknown"

    @property
    def storage_backend_mode(self) -> str:
        if self.blob_read_write_token and self.blob_read_write_token.strip():
            return "vercel_blob"
        return "local_temp"

    @property
    def direct_upload_enabled(self) -> bool:
        if self.enable_direct_blob_upload is not None:
            return bool(self.enable_direct_blob_upload and self.blob_read_write_token)
        return bool(self.is_vercel and self.blob_read_write_token)

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        for host in (
            self.vercel_url,
            self.vercel_branch_url,
            self.vercel_project_production_url,
        ):
            if host and host.strip():
                candidate = (
                    host.strip()
                    if host.strip().startswith("http")
                    else f"https://{host.strip()}"
                )
                if candidate not in origins:
                    origins.append(candidate)
        return origins

    @property
    def allowed_extensions_set(self) -> FrozenSet[str]:
        return frozenset(
            ext.strip().lower()
            if ext.strip().startswith(".")
            else f".{ext.strip().lower()}"
            for ext in self.allowed_excel_extensions.split(",")
            if ext.strip()
        )

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def direct_blob_upload_threshold_bytes(self) -> int:
        return self.direct_blob_upload_threshold_mb * 1024 * 1024

    @property
    def resolved_temp_dir(self) -> Path:
        path = Path(self.temp_upload_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
