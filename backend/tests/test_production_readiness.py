"""Phase 1-5 tests for Vercel production startup safety, DB/Blob requirements, and /api/health."""

from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceUnavailableError
from app.database.session import create_db_engine
from app.main import create_app
from app.storage.blob_storage import (
    LocalFileBlobStorage,
    UnconfiguredBlobStorage,
    VercelPrivateBlobStorage,
    create_blob_storage_backend,
)


def _clear_prod_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "VERCEL",
        "ENVIRONMENT",
        "DATABASE_URL",
        "POSTGRES_URL",
        "POSTGRES_PRISMA_URL",
        "POSTGRES_URL_NON_POOLING",
        "BLOB_READ_WRITE_TOKEN",
        "VERCEL_BLOB_READ_WRITE_TOKEN",
        "BLOB_STORE_ID",
        "VERCEL_OIDC_TOKEN",
        "VERCEL_OIDC_TOKEN_FILE",
        "TEMP_UPLOAD_DIR",
    ):
        monkeypatch.delenv(var, raising=False)


def test_missing_postgres_on_vercel_never_falls_back_to_sqlite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_prod_env(monkeypatch)
    monkeypatch.setenv("VERCEL", "1")

    settings = Settings(_env_file=None)
    assert settings.is_vercel is True
    assert settings.is_production is True
    assert settings.has_valid_postgres_config is False
    assert settings.database_configured is False
    assert settings.resolved_database_url == ""
    assert settings.database_engine_name == "unconfigured"
    assert settings.database_configuration_error is not None
    assert "PostgreSQL" in settings.database_configuration_error

    with pytest.raises(ValueError, match="PostgreSQL"):
        create_db_engine(settings)

    with pytest.raises(ValueError, match="PostgreSQL"):
        settings.validate_production_requirements()


def test_sqlite_url_explicitly_rejected_in_production_and_vercel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    sqlite_url = f"sqlite:///{(tmp_path / 'forbidden.db').as_posix()}"

    for env_key, env_val in (("VERCEL", "1"), ("ENVIRONMENT", "production")):
        _clear_prod_env(monkeypatch)
        monkeypatch.setenv(env_key, env_val)
        monkeypatch.setenv("DATABASE_URL", sqlite_url)
        monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_unit_secret")

        settings = Settings(_env_file=None)
        assert settings.is_production is True
        assert settings.has_valid_postgres_config is False
        assert settings.database_configured is False
        assert settings.resolved_database_url == ""
        assert settings.database_engine_name == "sqlite_disallowed"
        assert settings.database_configuration_error is not None
        assert "SQLite" in settings.database_configuration_error

        with pytest.raises(ValueError, match="SQLite"):
            create_db_engine(settings)


def test_missing_blob_credentials_never_fall_back_to_local_temp_in_production(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("POSTGRES_URL", "postgresql://user:pass@ep-db.neon.tech/excelcompare")

    settings = Settings(_env_file=None)
    assert settings.is_production is True
    assert settings.storage_backend_mode == "unconfigured"
    assert settings.has_blob_credentials() is False
    assert settings.blob_configuration_error() is not None

    backend = create_blob_storage_backend(
        base_temp_dir=tmp_path,
        blob_read_write_token=settings.blob_read_write_token,
        blob_store_id=settings.blob_store_id,
        vercel_oidc_token=settings.vercel_oidc_token,
        vercel_oidc_token_file=settings.vercel_oidc_token_file,
        is_production=settings.is_production,
        is_vercel=settings.is_vercel,
    )
    assert isinstance(backend, UnconfiguredBlobStorage)
    assert not isinstance(backend, LocalFileBlobStorage)
    assert backend.mode == "unconfigured"

    with pytest.raises(ServiceUnavailableError) as exc_info:
        backend.put_bytes("ws_123/file.xlsx", b"test")
    assert exc_info.value.status_code == 503

    with pytest.raises(ServiceUnavailableError):
        create_blob_storage_backend(
            base_temp_dir=tmp_path,
            is_production=True,
            is_vercel=True,
            allow_unconfigured_in_production=False,
        )


def test_vercel_api_entrypoint_imports_safely_without_db_or_blob_and_returns_503(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "vercel_tmp"))

    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    import app.core.config as cfg_mod
    import app.main as app_main_mod
    import api.index as vercel_entry

    get_settings.cache_clear()
    importlib.reload(cfg_mod)
    importlib.reload(app_main_mod)
    vercel_entry = importlib.reload(vercel_entry)

    try:
        assert isinstance(vercel_entry.app, FastAPI)
        assert vercel_entry.app.state.db_engine is None
        assert vercel_entry.app.state.db_initialized is False
        assert vercel_entry.app.state.db_error is not None
        assert vercel_entry.app.state.storage_error is not None
        assert len(vercel_entry.app.state.startup_errors) >= 2

        with TestClient(vercel_entry.app) as client:
            health_res = client.get("/api/health")
            assert health_res.status_code == 200
            health = health_res.json()
            assert health["status"] == "degraded"
            assert health["postgres_configured"] is False
            assert health["postgres_reachable"] is False
            assert health["blob_configured"] is False
            assert health["database"] == {"status": "unconfigured", "engine": "unconfigured"}
            assert health["storage"]["mode"] == "unconfigured"
            assert health["storage"]["configured"] is False
            assert len(health["configuration_errors"]) >= 2

            ws_res = client.post("/api/workspaces")
            assert ws_res.status_code == 503
            assert ws_res.json()["code"] == "DATABASE_NOT_CONFIGURED"

            hist_res = client.get("/api/comparisons/history")
            assert hist_res.status_code == 503
            assert hist_res.json()["code"] == "DATABASE_NOT_CONFIGURED"
    finally:
        # Restore non-Vercel app state on module globals for any subsequent imports
        _clear_prod_env(monkeypatch)
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'restore.db').as_posix()}")
        monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "restore_tmp"))
        get_settings.cache_clear()
        importlib.reload(cfg_mod)
        importlib.reload(app_main_mod)
        importlib.reload(vercel_entry)


def test_postgres_connection_failure_does_not_crash_startup_and_returns_degraded_and_503(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)

    settings = Settings(
        _env_file=None,
        vercel="1",
        environment="production",
        database_url="postgresql://user:secret@127.0.0.1:59999/excelcompare",
        blob_read_write_token="vercel_blob_rw_unit_secret",
        temp_upload_dir=str(tmp_path / "tmp"),
    )

    def _raise_unreachable(engine) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr("app.main.init_db", _raise_unreachable)
    monkeypatch.setattr("app.api.routes.health.check_db_health", lambda _eng: False)

    app = create_app(settings=settings)
    assert app.state.db_engine is not None
    assert app.state.db_initialized is False
    assert app.state.db_error is not None
    assert "secret" not in app.state.db_error

    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "degraded"
        assert health["postgres_configured"] is True
        assert health["postgres_reachable"] is False
        assert health["blob_configured"] is True
        assert health["database"] == {"status": "error", "engine": "postgresql"}
        assert health["storage"]["mode"] == "vercel_blob"
        assert health["storage"]["configured"] is True
        assert any("unreachable" in err.lower() for err in health["configuration_errors"])

        ws_res = client.post("/api/workspaces")
        assert ws_res.status_code == 503
        assert ws_res.json()["code"] == "DATABASE_UNAVAILABLE"
        assert "secret" not in ws_res.text

        hist_res = client.get("/api/comparisons/history")
        assert hist_res.status_code == 503
        assert hist_res.json()["code"] == "DATABASE_UNAVAILABLE"


def test_production_postgres_without_blob_returns_degraded_and_503_on_workspace_create(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    backing_sqlite = create_engine(f"sqlite:///{(tmp_path / 'pg_sim.db').as_posix()}")

    settings = Settings(
        _env_file=None,
        vercel="1",
        environment="production",
        database_url="postgresql://user:pass@ep-pooler.neon.tech/excelcompare?sslmode=require",
        temp_upload_dir=str(tmp_path / "tmp"),
    )

    monkeypatch.setattr("app.main.create_db_engine", lambda _s: backing_sqlite)
    app = create_app(settings=settings)

    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "degraded"
        assert health["postgres_configured"] is True
        assert health["postgres_reachable"] is True
        assert health["blob_configured"] is False
        assert health["database"] == {"status": "connected", "engine": "postgresql"}
        assert health["storage"]["mode"] == "unconfigured"
        assert health["storage"]["configured"] is False
        assert any("blob" in err.lower() for err in health["configuration_errors"])

        ws_res = client.post("/api/workspaces")
        assert ws_res.status_code == 503
        assert ws_res.json()["code"] == "BLOB_STORAGE_UNCONFIGURED"

    backing_sqlite.dispose()


def test_production_healthy_with_postgres_and_blob_rw_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    backing_sqlite = create_engine(f"sqlite:///{(tmp_path / 'pg_healthy_rw.db').as_posix()}")

    settings = Settings(
        _env_file=None,
        vercel="1",
        environment="production",
        database_url="postgresql://user:pass@ep-pooler.neon.tech/excelcompare?sslmode=require",
        blob_read_write_token="vercel_blob_rw_unit_secret",
        temp_upload_dir=str(tmp_path / "tmp"),
    )

    monkeypatch.setattr("app.main.create_db_engine", lambda _s: backing_sqlite)
    app = create_app(settings=settings)

    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        health = res.json()
        assert health["status"] == "ok"
        assert health["postgres_configured"] is True
        assert health["postgres_reachable"] is True
        assert health["blob_configured"] is True
        assert health["database"] == {"status": "connected", "engine": "postgresql"}
        assert health["storage"]["mode"] == "vercel_blob"
        assert health["storage"]["configured"] is True
        assert health["storage"]["auth_mode"] == "read_write_token"
        assert health["storage"]["direct_upload_enabled"] is True
        assert health["configuration_errors"] == []

        with backing_sqlite.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar() == 1

    backing_sqlite.dispose()


def test_production_healthy_with_postgres_and_vercel_oidc_blob_credentials(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    backing_sqlite = create_engine(f"sqlite:///{(tmp_path / 'pg_healthy_oidc.db').as_posix()}")

    # Case A: BLOB_STORE_ID on Vercel paired with per-request x-vercel-oidc-token header
    settings = Settings(
        _env_file=None,
        vercel="1",
        environment="production",
        database_url="postgresql://user:pass@ep-pooler.neon.tech/excelcompare?sslmode=require",
        blob_store_id="store_abc123",
        temp_upload_dir=str(tmp_path / "tmp"),
    )

    monkeypatch.setattr("app.main.create_db_engine", lambda _s: backing_sqlite)
    app = create_app(settings=settings)
    assert isinstance(app.state.blob_storage, VercelPrivateBlobStorage)

    with TestClient(app) as client:
        # Without any OIDC token (neither env nor request header), health is degraded
        missing_oidc = client.get("/api/health").json()
        assert missing_oidc["status"] == "degraded"
        assert missing_oidc["blob_configured"] is False
        assert missing_oidc["storage"]["mode"] == "unconfigured"
        assert any("oidc" in err.lower() for err in missing_oidc["configuration_errors"])

        # With Vercel per-request OIDC header, health reports ok & oidc auth mode
        with_header = client.get(
            "/api/health",
            headers={"x-vercel-oidc-token": "eyJhbGciOiJFUzI1NiJ9.oidc.sig"},
        ).json()
        assert with_header["status"] == "ok"
        assert with_header["postgres_configured"] is True
        assert with_header["postgres_reachable"] is True
        assert with_header["blob_configured"] is True
        assert with_header["storage"]["mode"] == "vercel_blob"
        assert with_header["storage"]["configured"] is True
        assert with_header["storage"]["auth_mode"] == "oidc"
        assert with_header["storage"]["direct_upload_enabled"] is False
        assert with_header["configuration_errors"] == []

    # Verify VercelPrivateBlobStorage can operate purely with BLOB_STORE_ID + VERCEL_OIDC_TOKEN
    captured: list[dict] = []

    class _PutRes:
        pathname = "ws_oidc/wb_1.xlsx"
        url = "https://store_abc123.private.blob.vercel-storage.com/ws_oidc/wb_1.xlsx"

    fake_sync = types.ModuleType("vercel.blob.sync")
    fake_sync.put_blob = lambda pathname, body, **kwargs: (captured.append(kwargs), _PutRes())[1]  # type: ignore
    fake_blob = types.ModuleType("vercel.blob")
    fake_blob.sync = fake_sync  # type: ignore
    fake_vercel = types.ModuleType("vercel")
    fake_vercel.blob = fake_blob  # type: ignore

    monkeypatch.setitem(sys.modules, "vercel", fake_vercel)
    monkeypatch.setitem(sys.modules, "vercel.blob", fake_blob)
    monkeypatch.setitem(sys.modules, "vercel.blob.sync", fake_sync)

    oidc_storage = VercelPrivateBlobStorage(
        store_id="store_abc123",
        oidc_token="eyJhbGciOiJFUzI1NiJ9.oidc.sig",
    )
    stored = oidc_storage.put_bytes("ws_oidc/wb_1.xlsx", b"payload")
    assert stored.mode == "vercel_blob"
    assert oidc_storage.auth_mode == "oidc"
    assert captured[0]["access"] == "private"

    backing_sqlite.dispose()


def test_local_development_preserves_sqlite_and_local_temp_behavior(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _clear_prod_env(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "dev_uploads"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'dev.db').as_posix()}")

    settings = Settings(_env_file=None)
    assert settings.is_production is False
    assert settings.database_engine_name == "sqlite"
    assert settings.storage_backend_mode == "local_temp"
    assert settings.configuration_errors() == []

    app = create_app(settings=settings)
    assert isinstance(app.state.blob_storage, LocalFileBlobStorage)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["database"] == {"status": "connected", "engine": "sqlite"}
        assert health["storage"]["mode"] == "local_temp"
        assert health["storage"]["configured"] is True
        assert health["configuration_errors"] == []

        ws = client.post("/api/workspaces")
        assert ws.status_code == 201
        hist = client.get("/api/comparisons/history")
        assert hist.status_code == 200
