"""Tests for environment configuration loading and validation."""

from pathlib import Path

from pydantic import ValidationError
import pytest

from app.core.config import Settings


def test_default_settings_load_cleanly() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "EXCELCOMPARE"
    assert settings.app_version == "0.1.0"
    assert settings.max_upload_size_mb == 25
    assert settings.max_upload_size_bytes == 25 * 1024 * 1024
    assert settings.allowed_extensions_set == frozenset({".xlsx", ".xls"})
    assert "http://localhost:5173" in settings.cors_origins_list


def test_environment_variable_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APP_NAME", "EXCELCOMPARE-STAGING")
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "40")
    monkeypatch.setenv("ALLOWED_EXCEL_EXTENSIONS", "xlsx, .xls")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173, https://app.example.com")
    monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "custom_tmp"))

    settings = Settings(_env_file=None)
    assert settings.app_name == "EXCELCOMPARE-STAGING"
    assert settings.environment == "staging"
    assert settings.max_upload_size_mb == 40
    assert settings.allowed_extensions_set == frozenset({".xlsx", ".xls"})
    assert settings.cors_origins_list == [
        "http://localhost:5173",
        "https://app.example.com",
    ]
    assert settings.resolved_temp_dir == tmp_path / "custom_tmp"


def test_invalid_log_level_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, log_level="VERBOSE")
