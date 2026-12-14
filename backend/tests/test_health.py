"""Tests for GET /api/health endpoint."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_operational_status(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "EXCELCOMPARE"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "test"
    assert payload["phase"] == "Stateless Temporary Processing"
    assert "database" not in payload
    assert payload["storage"] == {
        "mode": "local_temp",
        "temporary_only": True,
        "ttl_seconds": 900,
    }
    assert payload["upload_policy"] == {
        "max_upload_size_mb": 5,
        "max_combined_upload_size_mb": 50,
        "allowed_extensions": [".xls", ".xlsx"],
        "source_files_immutable": True,
        "auto_cleanup_enabled": True,
    }
    assert "timestamp" in payload
    assert "X-Request-ID" in response.headers
