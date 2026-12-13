"""Pytest fixtures providing isolated test settings and FastAPI TestClient."""

from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Create isolated Settings pointing to temporary SQLite and upload directories."""
    db_file = tmp_path / "test_excelcompare.db"
    temp_dir = tmp_path / "uploads"
    return Settings(
        environment="test",
        debug=False,
        log_level="WARNING",
        database_url=f"sqlite:///{db_file.as_posix()}",
        temp_upload_dir=str(temp_dir),
        max_upload_size_mb=5,
        cors_origins="http://localhost:5173,http://127.0.0.1:5173",
    )


@pytest.fixture()
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Provide a TestClient with lifespan startup/shutdown executed."""
    application = create_app(settings=test_settings)
    with TestClient(application) as test_client:
        yield test_client
