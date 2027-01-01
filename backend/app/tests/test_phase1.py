"""Phase 1 tests: config, CORS, errors, logging, DB manager, health, and Alembic."""

import json
import logging
import subprocess
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import OperationalError

from app.api.routes.health import get_db_manager
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from app.core.logging import (
    JsonFormatter,
    extract_session_id_from_path,
    redact_value,
    request_id_var,
    sanitize_request_id,
    session_id_var,
)
from app.db.session import DatabaseHealth, DatabaseManager
from app.main import create_app


class _FakeManager(DatabaseManager):
    """Test double returning deterministic DatabaseHealth probes."""

    def __init__(self, health: DatabaseHealth) -> None:
        super().__init__()
        self._health = health
        self.disposed = False

    def configure(self, settings: Settings) -> None:
        return None

    async def dispose(self) -> None:
        self.disposed = True

    async def check_health(self) -> DatabaseHealth:
        return self._health


# --- Config ---


def test_settings_defaults_have_no_hardcoded_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(_env_file=None)
    assert settings.database_url is None
    assert settings.cors_allowed_origins_list == ["http://localhost:5173"]


def test_settings_empty_database_url_normalizes_to_none() -> None:
    settings = Settings(_env_file=None, database_url="   ")
    assert settings.database_url is None


def test_settings_rejects_wildcard_and_empty_cors_origins() -> None:
    with pytest.raises(ValidationError, match="Wildcard"):
        Settings(_env_file=None, cors_allowed_origins="*")
    with pytest.raises(ValidationError, match="at least one explicit origin"):
        Settings(_env_file=None, cors_allowed_origins=" , ")


def test_settings_parses_multiple_cors_origins() -> None:
    settings = Settings(
        _env_file=None,
        cors_allowed_origins="http://localhost:5173/, https://veritas.example.com",
    )
    assert settings.cors_allowed_origins_list == [
        "http://localhost:5173",
        "https://veritas.example.com",
    ]


# --- Health Endpoint ---


@pytest.mark.parametrize(
    ("health", "expected_http", "expected_status"),
    [
        (DatabaseHealth(database="ok", pgvector="ok"), 200, "ok"),
        (DatabaseHealth(database="unconfigured", pgvector="unknown"), 200, "degraded"),
        (DatabaseHealth(database="ok", pgvector="missing"), 503, "degraded"),
        (DatabaseHealth(database="unavailable", pgvector="unavailable"), 503, "error"),
    ],
)
def test_health_endpoint_status_matrix(
    health: DatabaseHealth, expected_http: int, expected_status: str
) -> None:
    settings = Settings(_env_file=None, app_env="test")
    fake_manager = _FakeManager(health)
    app = create_app(settings, manager=fake_manager)
    app.dependency_overrides[get_db_manager] = lambda: fake_manager

    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == expected_http
    body = response.json()
    assert body["status"] == expected_status
    assert body["database"] == health.database
    assert body["pgvector"] == health.pgvector
    assert fake_manager.disposed is True


# --- CORS ---


def test_cors_allows_configured_origin_and_denies_others() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        cors_allowed_origins="http://localhost:5173",
    )
    fake_manager = _FakeManager(DatabaseHealth(database="ok", pgvector="ok"))
    app = create_app(settings, manager=fake_manager)
    app.dependency_overrides[get_db_manager] = lambda: fake_manager

    with TestClient(app) as client:
        allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
        denied = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
        preflight_ok = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        preflight_bad = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "x-request-id" in allowed.headers.get("access-control-expose-headers", "").lower()
    assert "access-control-allow-origin" not in denied.headers
    assert preflight_ok.status_code == 200
    assert preflight_ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert preflight_bad.status_code == 400
    assert "access-control-allow-origin" not in preflight_bad.headers


# --- Centralized Error Envelope ---


def test_error_handlers_return_standard_envelope_without_leaking_secrets() -> None:
    settings = Settings(_env_file=None, app_env="test")
    app = create_app(settings, manager=DatabaseManager())

    class Payload(BaseModel):
        question: str

    test_router = APIRouter(prefix="/api/v1/_test")

    @test_router.get("/not-found")
    async def raise_not_found() -> None:
        raise NotFoundError("Session was not found.")

    @test_router.get("/conflict")
    async def raise_conflict() -> None:
        raise ConflictError("The research plan must be approved before searching.")

    @test_router.post("/validate")
    async def validate_payload(body: Payload) -> dict[str, str]:
        return {"question": body.question}

    @test_router.get("/boom")
    async def raise_unexpected() -> None:
        raise RuntimeError("secret-db-password-leak")

    app.include_router(test_router)

    with TestClient(app, raise_server_exceptions=False) as client:
        r404 = client.get("/api/v1/_test/not-found", headers={"X-Request-ID": "req-abc-123"})
        r409 = client.get("/api/v1/_test/conflict")
        r422 = client.post("/api/v1/_test/validate", json={"wrong": "sk-super-secret"})
        r500 = client.get("/api/v1/_test/boom")
        r_unknown = client.get("/api/v1/does-not-exist")

    assert r404.status_code == 404
    assert r404.json() == {
        "error": {
            "code": "not_found",
            "message": "Session was not found.",
            "request_id": "req-abc-123",
        }
    }
    assert r404.headers["x-request-id"] == "req-abc-123"

    assert r409.status_code == 409
    assert r409.json()["error"]["code"] == "invalid_state_transition"

    assert r422.status_code == 422
    assert r422.json()["error"]["code"] == "validation_error"
    assert "sk-super-secret" not in r422.text

    assert r500.status_code == 500
    assert r500.json()["error"]["code"] == "internal_server_error"
    assert "secret-db-password-leak" not in r500.text
    assert "Traceback" not in r500.text

    assert r_unknown.status_code == 404
    assert r_unknown.json()["error"]["code"] == "not_found"


# --- Structured Logging & Redaction ---


def test_json_formatter_includes_correlation_ids_and_redacts_secrets() -> None:
    req_token = request_id_var.set("req-1")
    sess_token = session_id_var.set("11111111-1111-1111-1111-111111111111")
    try:
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello",
            args=(),
            exc_info=None,
        )
        record.api_key = "top-secret-key"
        record.safe_field = "visible"
        parsed = json.loads(formatter.format(record))
    finally:
        request_id_var.reset(req_token)
        session_id_var.reset(sess_token)

    assert parsed["request_id"] == "req-1"
    assert parsed["session_id"] == "11111111-1111-1111-1111-111111111111"
    assert parsed["api_key"] == "[REDACTED]"
    assert parsed["safe_field"] == "visible"


def test_redact_value_and_request_session_helpers() -> None:
    redacted = redact_value(
        {
            "database_url": "postgresql+asyncpg://u:p@host/db",
            "nested": [{"token": "abc", "name": "ok"}],
        }
    )
    assert redacted["database_url"] == "[REDACTED]"
    assert redacted["nested"][0]["token"] == "[REDACTED]"
    assert redacted["nested"][0]["name"] == "ok"

    assert (
        extract_session_id_from_path(
            "/api/v1/sessions/123e4567-e89b-12d3-a456-426614174000/plan"
        )
        == "123e4567-e89b-12d3-a456-426614174000"
    )
    assert extract_session_id_from_path("/api/v1/sessions/not-a-uuid/plan") is None
    assert sanitize_request_id("bad\nheader") != "bad\nheader"
    assert sanitize_request_id("safe-id_1.0") == "safe-id_1.0"


# --- DatabaseManager & Async Connectivity ---


async def test_database_manager_unconfigured_behavior() -> None:
    manager = DatabaseManager()
    manager.configure(Settings(_env_file=None, database_url=None))
    assert manager.is_configured is False
    assert await manager.check_health() == DatabaseHealth(
        database="unconfigured", pgvector="unknown"
    )

    with pytest.raises(ServiceUnavailableError):
        async for _ in manager.session():
            pass


async def test_database_manager_check_health_paths() -> None:
    manager = DatabaseManager()

    # Case 1: SELECT 1 succeeds and pgvector exists
    mock_conn = AsyncMock()
    res_one = MagicMock()
    res_vec = MagicMock()
    res_vec.scalar.return_value = 1
    mock_conn.execute.side_effect = [res_one, res_vec]
    ctx = AsyncMock()
    ctx.__aenter__.return_value = mock_conn
    ctx.__aexit__.return_value = False
    mock_engine = MagicMock()
    mock_engine.connect.return_value = ctx
    manager._engine = mock_engine
    assert await manager.check_health() == DatabaseHealth(database="ok", pgvector="ok")

    # Case 2: pgvector missing
    res_vec_missing = MagicMock()
    res_vec_missing.scalar.return_value = None
    mock_conn.execute.side_effect = [res_one, res_vec_missing]
    assert await manager.check_health() == DatabaseHealth(database="ok", pgvector="missing")

    # Case 3: connection raises OperationalError
    mock_conn.execute.side_effect = OperationalError("SELECT 1", {}, Exception("down"))
    assert await manager.check_health() == DatabaseHealth(
        database="unavailable", pgvector="unavailable"
    )


async def test_database_manager_session_rolls_back_on_exception() -> None:
    manager = DatabaseManager()
    mock_session = AsyncMock()
    session_ctx = AsyncMock()
    session_ctx.__aenter__.return_value = mock_session
    session_ctx.__aexit__.return_value = False
    manager._session_factory = MagicMock(return_value=session_ctx)

    gen = manager.session()
    yielded = await anext(gen)
    assert yielded is mock_session
    with pytest.raises(ValueError, match="boom"):
        await gen.athrow(ValueError("boom"))

    mock_session.rollback.assert_awaited_once()


# --- Alembic Offline SQL Verification ---


def test_alembic_initial_migration_generates_pgvector_sql() -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Alembic failed: {result.stderr}"
    assert "CREATE EXTENSION IF NOT EXISTS vector" in result.stdout
    assert "0001_enable_pgvector" in result.stdout
