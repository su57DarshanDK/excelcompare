"""Tests for FastAPI application initialization, CORS, SQLite setup, and error handling."""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.config import Settings
from app.main import create_app


def test_application_initializes_database_and_temp_dir(test_settings: Settings) -> None:
    app = create_app(settings=test_settings)
    with TestClient(app) as client:
        assert Path(test_settings.temp_upload_dir).exists()
        inspector = inspect(app.state.db_engine)
        assert "comparison_jobs" in inspector.get_table_names()

        response = client.get("/api/health")
        assert response.status_code == 200


def test_cors_allows_local_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_structured_error_response_on_unknown_route(client: TestClient) -> None:
    response = client.get("/api/nonexistent-route")
    assert response.status_code == 404
    body = response.json()
    assert body["status"] == "error"
    assert body["code"] == "NOT_FOUND"
    assert "request_id" in body
    assert "timestamp" in body
    assert response.headers.get("X-Request-ID") == body["request_id"]
