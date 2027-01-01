"""Structured JSON logging with request/session correlation IDs and secret redaction."""

import contextvars
import json
import logging
import re
import sys
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
session_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "session_id", default=None
)

_SENSITIVE_KEY_PARTS = (
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "database_url",
    "password",
    "secret",
    "token",
)

_SESSION_PATH_RE = re.compile(r"/sessions/([0-9a-fA-F-]{36})(?:/|$)")
_MAX_REQUEST_ID_LENGTH = 128

_RESERVED_LOG_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "thread",
        "threadName",
        "taskName",
    }
)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in _SENSITIVE_KEY_PARTS)


def redact_value(value: Any) -> Any:
    """Recursively redact sensitive keys from structured mapping/list payloads."""
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if _is_sensitive_key(str(k)) else redact_value(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    return value


def extract_session_id_from_path(path: str) -> str | None:
    """Extract and validate a session UUID from a request path when present."""
    match = _SESSION_PATH_RE.search(path)
    if not match:
        return None
    raw = match.group(1)
    try:
        return str(UUID(raw))
    except ValueError:
        return None


def get_request_id() -> str | None:
    """Return the active correlation request ID for the current async context."""
    return request_id_var.get()


def sanitize_request_id(raw: str | None) -> str:
    """Accept a safe client-supplied X-Request-ID or generate a fresh UUID4."""
    if raw:
        candidate = raw.strip()
        if (
            0 < len(candidate) <= _MAX_REQUEST_ID_LENGTH
            and all(ch.isalnum() or ch in "-_." for ch in candidate)
        ):
            return candidate
    return str(uuid4())


class JsonFormatter(logging.Formatter):
    """Render log records as single-line JSON with correlation IDs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
            "session_id": getattr(record, "session_id", None) or session_id_var.get(),
        }

        for key, value in record.__dict__.items():
            if key in _RESERVED_LOG_ATTRS or key in payload or key.startswith("_"):
                continue
            payload[key] = "[REDACTED]" if _is_sensitive_key(key) else redact_value(value)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON output."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root.handlers.clear()
    root.addHandler(handler)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Bind request/session correlation IDs and emit structured request logs."""

    def __init__(self, app: Any) -> None:
        super().__init__(app)
        self._logger = logging.getLogger("app.http")

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        req_id = sanitize_request_id(request.headers.get("x-request-id"))
        sess_id = extract_session_id_from_path(request.url.path)

        req_token = request_id_var.set(req_id)
        sess_token = session_id_var.set(sess_id)
        request.state.request_id = req_id
        request.state.session_id = sess_id

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            self._logger.exception(
                "request.failed",
                extra={
                    "http_method": request.method,
                    "http_path": request.url.path,
                    "duration_ms": duration_ms,
                },
            )
            raise
        else:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            response.headers["X-Request-ID"] = req_id
            self._logger.info(
                "request.completed",
                extra={
                    "http_method": request.method,
                    "http_path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            return response
        finally:
            request_id_var.reset(req_token)
            session_id_var.reset(sess_token)
