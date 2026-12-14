"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import FrozenSet, List, Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]

# Vercel Serverless Functions enforce a hard 4.5 MB HTTP payload ceiling.
# Keep a 4 MiB (4,194,304 bytes) margin for single and combined stateless payloads.
VERCEL_SERVERLESS_MAX_UPLOAD_MB = 4


def _is_vercel_env() -> bool:
    vercel_flag = os.getenv("VERCEL", "").strip().lower()
    return bool(vercel_flag and vercel_flag not in {"0", "false"})


def _default_temp_upload_dir() -> str:
    if _is_vercel_env():
        return "/tmp/excelcompare_uploads"
    return str(BACKEND_ROOT / "tmp" / "excelcompare_uploads")


def _default_max_upload_size_mb() -> int:
    return VERCEL_SERVERLESS_MAX_UPLOAD_MB if _is_vercel_env() else 25


def _default_max_combined_upload_size_mb() -> int:
    return VERCEL_SERVERLESS_MAX_UPLOAD_MB if _is_vercel_env() else 50


class Settings(BaseSettings):
    """Typed runtime settings for the temporary, stateless EXCELCOMPARE backend."""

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

    max_upload_size_mb: int = Field(default_factory=_default_max_upload_size_mb, ge=1, le=250)
    max_combined_upload_size_mb: int = Field(
        default_factory=_default_max_combined_upload_size_mb, ge=1, le=500
    )
    allowed_excel_extensions: str = Field(default=".xlsx,.xls")
    temp_upload_dir: str = Field(default_factory=_default_temp_upload_dir)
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
    def storage_backend_mode(self) -> str:
        return "stateless_memory" if self.is_vercel else "local_temp"

    @property
    def effective_max_upload_size_mb(self) -> int:
        if self.is_vercel:
            return min(self.max_upload_size_mb, VERCEL_SERVERLESS_MAX_UPLOAD_MB)
        return self.max_upload_size_mb

    @property
    def effective_max_combined_upload_size_mb(self) -> int:
        if self.is_vercel:
            return min(self.max_combined_upload_size_mb, VERCEL_SERVERLESS_MAX_UPLOAD_MB)
        return self.max_combined_upload_size_mb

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
        return self.effective_max_upload_size_mb * 1024 * 1024

    @property
    def max_combined_upload_size_bytes(self) -> int:
        return self.effective_max_combined_upload_size_mb * 1024 * 1024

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
