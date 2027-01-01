"""Centralized application exceptions and FastAPI error handlers."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_request_id, sanitize_request_id
from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base structured domain/API exception mapped to the standard error envelope."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__(
            code="not_found",
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ConflictError(AppError):
    """Raised on illegal state transitions or duplicate workflow starts."""

    def __init__(
        self,
        message: str = "The request conflicts with the current resource state.",
        code: str = "invalid_state_transition",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )


class ValidationAppError(AppError):
    """Raised for domain input validation failures."""

    def __init__(
        self,
        message: str = "The submitted input is invalid.",
        code: str = "validation_error",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class RateLimitError(AppError):
    """Raised when an upstream provider or API rate limit is hit."""

    def __init__(
        self,
        message: str = "Rate limit exceeded. Please retry after a short delay.",
    ) -> None:
        super().__init__(
            code="rate_limit_exceeded",
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class ServiceUnavailableError(AppError):
    """Raised when a required backend dependency or database is unavailable."""

    def __init__(
        self,
        message: str = "A required backend service is temporarily unavailable.",
        code: str = "service_unavailable",
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


def _resolve_request_id(request: Request) -> str:
    state_req_id = getattr(request.state, "request_id", None)
    if state_req_id:
        return str(state_req_id)
    ctx_req_id = get_request_id()
    if ctx_req_id:
        return ctx_req_id
    return sanitize_request_id(request.headers.get("x-request-id"))


def build_error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
) -> JSONResponse:
    """Create a JSONResponse conforming to the standard error schema."""
    req_id = _resolve_request_id(request)
    body = ErrorResponse(
        error=ErrorDetail(code=code, message=message, request_id=req_id)
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        headers={"X-Request-ID": req_id},
    )


def _http_status_to_code(status_code: int) -> str:
    mapping = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        422: "validation_error",
        429: "rate_limit_exceeded",
        503: "service_unavailable",
    }
    return mapping.get(status_code, f"http_{status_code}")


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "The request could not be handled."
        return build_error_response(
            request=request,
            status_code=exc.status_code,
            code=_http_status_to_code(exc.status_code),
            message=message,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Summarize invalid fields safely without echoing raw request payloads.
        fields = [
            ".".join(str(part) for part in err.get("loc", ()) if part != "body")
            for err in exc.errors()
        ]
        summary = ", ".join(f for f in fields if f)
        message = (
            f"Invalid request input for field(s): {summary}."
            if summary
            else "Invalid request input."
        )
        return build_error_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="validation_error",
            message=message,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = _resolve_request_id(request)
        logger.exception(
            "unhandled.exception",
            extra={"request_id": req_id, "error_type": type(exc).__name__},
        )
        return build_error_response(
            request=request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_server_error",
            message="An unexpected internal error occurred.",
        )
