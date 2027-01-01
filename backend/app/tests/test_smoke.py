"""Smoke tests for FastAPI app import, /api/v1 prefix, and OpenAPI schema."""

from fastapi.testclient import TestClient

from app import __version__
from app.api.routes.health import SERVICE_NAME
from app.core.config import Settings
from app.db.session import DatabaseManager
from app.main import API_V1_PREFIX, create_app


def test_app_mounts_health_under_api_v1_prefix() -> None:
    settings = Settings(app_env="test", database_url=None)
    app = create_app(settings, manager=DatabaseManager())

    with TestClient(app) as client:
        response = client.get(f"{API_V1_PREFIX}/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["service"] == SERVICE_NAME
    assert body["version"] == __version__
    assert body["environment"] == "test"
    assert body["database"] == "unconfigured"
    assert body["pgvector"] == "unknown"
    assert isinstance(body["timestamp"], str) and len(body["timestamp"]) > 0
    assert "x-request-id" in response.headers


def test_openapi_schema_exposes_health_route() -> None:
    settings = Settings(app_env="test", database_url=None)
    app = create_app(settings, manager=DatabaseManager())
    schema = app.openapi()

    assert schema["info"]["version"] == __version__
    assert "/api/v1/health" in schema["paths"]
    assert "get" in schema["paths"]["/api/v1/health"]
