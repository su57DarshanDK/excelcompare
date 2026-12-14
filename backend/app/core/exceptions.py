"""Structured application exceptions and FastAPI exception handlers."""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx
from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application error rendered as a structured JSON payload."""

    def __init__(
        self,
        message: str,
        code: str = "APP_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[List[ErrorDetail]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or []


class FileSecurityError(AppError):
    """Raised when an uploaded file fails extension, size, or signature checks."""

    def __init__(
        self,
        message: str,
        code: str = "FILE_SECURITY_VIOLATION",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[List[ErrorDetail]] = None,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details=details,
        )


class ValidationAppError(AppError):
    """Raised on domain validation failures."""

    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        details: Optional[List[ErrorDetail]] = None,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class NotFoundAppError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str, code: str = "NOT_FOUND") -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_404_NOT_FOUND,
        )


class WorkspaceExpiredError(AppError):
    """Raised when a temporary comparison workspace has expired."""

    def __init__(
        self,
        message: str = "Comparison workspace has expired. Please create a new workspace and re-upload your workbooks.",
    ) -> None:
        super().__init__(
            message=message,
            code="WORKSPACE_EXPIRED",
            status_code=status.HTTP_410_GONE,
        )


class WorkbookProcessingError(AppError):
    """Raised when an Excel workbook is corrupted, password-protected, or unreadable."""

    def __init__(
        self,
        message: str,
        code: str = "WORKBOOK_PROCESSING_ERROR",
        status_code: int = status.HTTP_422_UNPROCESSABLE_ENTITY,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
        )


class ServiceUnavailableError(AppError):
    """Raised when required backing services (PostgreSQL or private Blob) are unavailable."""

    def __init__(
        self,
        message: str,
        code: str = "SERVICE_UNAVAILABLE",
        details: Optional[List[ErrorDetail]] = None,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


def _build_error_payload(
    code: str,
    message: str,
    details: Optional[List[ErrorDetail]] = None,
) -> Dict[str, Any]:
    payload = ErrorResponse(
        code=code,
        message=message,
        details=details or [],
        request_id=request_id_ctx.get(),
        timestamp=datetime.now(timezone.utc),
    )
    return payload.model_dump(mode="json")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global structured exception handlers to the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        logger.warning("Application error [%s]: %s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_build_error_payload(
                code=exc.code,
                message=exc.message,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in err.get("loc", ())),
                issue=err.get("msg", "Invalid input"),
            )
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_build_error_payload(
                code="REQUEST_VALIDATION_ERROR",
                message="Request validation failed.",
                details=details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
        detail_msg = exc.detail if isinstance(exc.detail, str) else "HTTP error"
        return JSONResponse(
            status_code=exc.status_code,
            content=_build_error_payload(code=code, message=detail_msg),
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    @app.exception_handler(SQLAlchemyTimeoutError)
    async def handle_database_unavailable_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error("Database connectivity error [%s]", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_build_error_payload(
                code="DATABASE_UNAVAILABLE",
                message=(
                    "Database is currently unavailable. Please verify PostgreSQL "
                    "configuration and connectivity."
                ),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred.",
            ),
        )
