"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import FrozenSet, List, Optional
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_SQLITE_URL = f"sqlite:///{(BACKEND_ROOT / 'data' / 'excelcompare.db').as_posix()}"


def _default_temp_upload_dir() -> str:
    vercel_flag = os.getenv("VERCEL", "").strip().lower()
    if vercel_flag and vercel_flag not in {"0", "false"}:
        return "/tmp/excelcompare_uploads"
    return str(BACKEND_ROOT / "tmp" / "excelcompare_uploads")


def normalize_database_url(raw_url: str) -> str:
    """Normalize Postgres/SQLite connection strings for SQLAlchemy + psycopg."""
    cleaned = raw_url.strip()
    if not cleaned:
        return ""
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def is_valid_postgres_url(raw_url: str) -> bool:
    """Return True when the given URL is a syntactically valid PostgreSQL DSN."""
    normalized = normalize_database_url(raw_url)
    if not normalized or not normalized.startswith("postgresql"):
        return False
    try:
        parsed = urlparse(normalized)
    except ValueError:
        return False
    return bool(parsed.hostname or "host=" in (parsed.query or ""))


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
    # Defaults to None so production/Vercel never silently falls back to local SQLite.
    database_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "database_url",
            "DATABASE_URL",
            "POSTGRES_URL",
            "POSTGRES_PRISMA_URL",
            "POSTGRES_URL_NON_POOLING",
        ),
    )

    # Private Vercel Blob storage credentials (production: token or Vercel OIDC + store ID)
    blob_read_write_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "blob_read_write_token",
            "BLOB_READ_WRITE_TOKEN",
            "VERCEL_BLOB_READ_WRITE_TOKEN",
        ),
    )
    blob_store_id: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("blob_store_id", "BLOB_STORE_ID"),
    )
    vercel_oidc_token: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("vercel_oidc_token", "VERCEL_OIDC_TOKEN"),
    )
    vercel_oidc_token_file: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("vercel_oidc_token_file", "VERCEL_OIDC_TOKEN_FILE"),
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
    def is_production(self) -> bool:
        """True on Vercel serverless deployments or when ENVIRONMENT=production."""
        return bool(self.is_vercel or self.environment == "production")

    @property
    def has_valid_postgres_config(self) -> bool:
        raw = (self.database_url or "").strip()
        return bool(raw and is_valid_postgres_url(raw))

    @property
    def database_configured(self) -> bool:
        """True when DB is valid for the active runtime (SQLite in dev/test, Postgres in prod)."""
        return self.database_configuration_error is None

    @property
    def database_configuration_error(self) -> Optional[str]:
        raw = (self.database_url or "").strip()
        if not self.is_production:
            return None
        if not raw:
            return (
                "PostgreSQL database is not configured. Set DATABASE_URL or POSTGRES_URL "
                "in your Vercel environment variables."
            )
        normalized = normalize_database_url(raw)
        if normalized.startswith("sqlite"):
            return (
                "SQLite is disabled in production/Vercel. Configure a valid PostgreSQL "
                "connection URL via DATABASE_URL or POSTGRES_URL."
            )
        if not is_valid_postgres_url(raw):
            return (
                "Database URL is not a valid PostgreSQL connection string. "
                "Set a valid PostgreSQL URL via DATABASE_URL or POSTGRES_URL."
            )
        return None

    @property
    def resolved_database_url(self) -> str:
        raw = (self.database_url or "").strip()
        if self.is_production:
            if self.database_configuration_error is not None:
                return ""
            return normalize_database_url(raw)
        if not raw:
            return _DEFAULT_SQLITE_URL
        return normalize_database_url(raw)

    @property
    def database_engine_name(self) -> str:
        raw = (self.database_url or "").strip()
        if self.is_production:
            if not raw:
                return "unconfigured"
            normalized = normalize_database_url(raw)
            if normalized.startswith("sqlite"):
                return "sqlite_disallowed"
            if is_valid_postgres_url(raw):
                return "postgresql"
            return "invalid"
        db_url = self.resolved_database_url
        if db_url.startswith("postgresql"):
            return "postgresql"
        if db_url.startswith("sqlite"):
            return "sqlite"
        return db_url.split(":", 1)[0] or "unknown"

    @property
    def has_blob_read_write_token(self) -> bool:
        return bool(self.blob_read_write_token and self.blob_read_write_token.strip())

    @property
    def has_blob_store_id(self) -> bool:
        return bool(self.blob_store_id and self.blob_store_id.strip())

    @property
    def has_env_oidc_token(self) -> bool:
        if self.vercel_oidc_token and self.vercel_oidc_token.strip():
            return True
        if self.vercel_oidc_token_file and self.vercel_oidc_token_file.strip():
            token_path = Path(self.vercel_oidc_token_file.strip())
            try:
                return token_path.is_file() and bool(token_path.read_text(encoding="utf-8").strip())
            except OSError:
                return False
        return False

    def has_blob_credentials(self, has_request_oidc_token: bool = False) -> bool:
        """Return True when either a Blob RW token or BLOB_STORE_ID + OIDC token is present."""
        if self.has_blob_read_write_token:
            return True
        if self.has_blob_store_id and (self.has_env_oidc_token or has_request_oidc_token):
            return True
        return False

    def resolve_blob_auth_mode(self, has_request_oidc_token: bool = False) -> str:
        if self.has_blob_store_id and (self.has_env_oidc_token or has_request_oidc_token):
            return "oidc"
        if self.has_blob_read_write_token:
            return "read_write_token"
        if not self.is_production:
            return "local_temp"
        return "unconfigured"

    def blob_configuration_error(self, has_request_oidc_token: bool = False) -> Optional[str]:
        if not self.is_production:
            return None
        if self.has_blob_credentials(has_request_oidc_token=has_request_oidc_token):
            return None
        if self.has_blob_store_id:
            return (
                "BLOB_STORE_ID is set, but no Vercel OIDC token "
                "(VERCEL_OIDC_TOKEN / x-vercel-oidc-token) or BLOB_READ_WRITE_TOKEN is available."
            )
        return (
            "Private Vercel Blob storage is not configured. Connect a private Vercel Blob "
            "store (BLOB_READ_WRITE_TOKEN, or BLOB_STORE_ID with Vercel OIDC)."
        )

    @property
    def storage_backend_mode(self) -> str:
        if self.has_blob_read_write_token or (self.has_blob_store_id and self.has_env_oidc_token):
            return "vercel_blob"
        if self.is_production:
            return "unconfigured"
        return "local_temp"

    @property
    def direct_upload_enabled(self) -> bool:
        if self.enable_direct_blob_upload is not None:
            return bool(self.enable_direct_blob_upload and self.has_blob_read_write_token)
        return bool(self.is_vercel and self.has_blob_read_write_token)

    def configuration_errors(self, has_request_oidc_token: bool = False) -> List[str]:
        """Collect all missing/invalid production configuration requirements."""
        errors: List[str] = []
        db_err = self.database_configuration_error
        if db_err:
            errors.append(db_err)
        blob_err = self.blob_configuration_error(has_request_oidc_token=has_request_oidc_token)
        if blob_err:
            errors.append(blob_err)
        return errors

    def validate_production_requirements(self, has_request_oidc_token: bool = False) -> None:
        """Raise ValueError if production storage or PostgreSQL settings are incomplete."""
        errors = self.configuration_errors(has_request_oidc_token=has_request_oidc_token)
        if errors:
            raise ValueError("; ".join(errors))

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
