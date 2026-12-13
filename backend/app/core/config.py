"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed runtime settings for the EXCELCOMPARE backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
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

    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_ROOT / 'data' / 'excelcompare.db').as_posix()}"
    )

    max_upload_size_mb: int = Field(default=25, ge=1, le=250)
    allowed_excel_extensions: str = Field(default=".xlsx,.xls")
    temp_upload_dir: str = Field(
        default=str(BACKEND_ROOT / "tmp" / "excelcompare_uploads")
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
    def cors_origins_list(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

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
    def resolved_temp_dir(self) -> Path:
        path = Path(self.temp_upload_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
