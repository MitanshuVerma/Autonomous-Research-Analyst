"""Phase 0 smoke tests for the minimal FastAPI application."""

from fastapi.testclient import TestClient

from app import __version__
from app.main import SERVICE_NAME, app


def test_health_endpoint_returns_ok_contract() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == SERVICE_NAME
    assert body["version"] == __version__
    assert isinstance(body["timestamp"], str) and len(body["timestamp"]) > 0


def test_openapi_schema_exposes_health_route() -> None:
    schema = app.openapi()
    assert schema["info"]["version"] == __version__
    assert "/api/v1/health" in schema["paths"]
    assert "get" in schema["paths"]["/api/v1/health"]
