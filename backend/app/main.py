"""EXCELCOMPARE FastAPI application factory and ASGI entrypoint."""

from contextlib import asynccontextmanager, nullcontext
import logging
import time
from typing import AsyncIterator, List, Optional
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceUnavailableError, register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.security import cleanup_expired_temp_files
from app.database.session import (
    create_db_engine,
    create_session_factory,
    init_db,
)
from app.services.file_service import FileProcessingBoundaryService
from app.services.workbook_service import WorkbookService
from app.services.workspace_service import WorkspaceService
from app.storage.blob_storage import create_blob_storage_backend

try:
    from vercel.headers import HeadersContext as _VercelHeadersContext
except ImportError:  # pragma: no cover - optional outside Vercel SDK
    _VercelHeadersContext = None

logger = logging.getLogger(__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    engine = None
    session_factory = None
    initial_db_error = resolved_settings.database_configuration_error
    if initial_db_error is None:
        try:
            engine = create_db_engine(resolved_settings)
            session_factory = create_session_factory(engine)
        except Exception as exc:
            initial_db_error = f"Database engine initialization failed ({type(exc).__name__})."
            logger.error("Failed to create database engine: %s", type(exc).__name__)

    blob_storage = create_blob_storage_backend(
        base_temp_dir=resolved_settings.resolved_temp_dir,
        blob_read_write_token=resolved_settings.blob_read_write_token,
        blob_store_id=resolved_settings.blob_store_id,
        vercel_oidc_token=resolved_settings.vercel_oidc_token,
        vercel_oidc_token_file=resolved_settings.vercel_oidc_token_file,
        is_production=resolved_settings.is_production,
        is_vercel=resolved_settings.is_vercel,
        allow_unconfigured_in_production=True,
    )
    initial_storage_error = resolved_settings.blob_configuration_error()

    application = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Enterprise-grade Excel period comparison and audit reporting platform."
        ),
        debug=resolved_settings.debug,
    )

    def ensure_temp_dir_ready() -> None:
        try:
            resolved_settings.resolved_temp_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.warning("Unable to prepare temp directory: %s", type(exc).__name__)

    def ensure_database_ready() -> bool:
        config_error = resolved_settings.database_configuration_error
        if config_error:
            application.state.db_error = config_error
            application.state.db_initialized = False
            return False
        if application.state.db_engine is None or application.state.session_factory is None:
            application.state.db_error = (
                application.state.db_error or "Database engine is not initialized."
            )
            application.state.db_initialized = False
            return False
        if application.state.db_initialized:
            return True
        try:
            init_db(application.state.db_engine)
            application.state.db_initialized = True
            application.state.db_error = None
            return True
        except Exception as exc:
            err_msg = f"PostgreSQL database is unreachable ({type(exc).__name__})."
            application.state.db_error = err_msg
            application.state.db_initialized = False
            logger.warning("Database schema initialization deferred: %s", type(exc).__name__)
            return False

    def require_database_ready() -> None:
        if not ensure_database_ready():
            code = (
                "DATABASE_NOT_CONFIGURED"
                if resolved_settings.database_configuration_error
                else "DATABASE_UNAVAILABLE"
            )
            raise ServiceUnavailableError(
                message=(
                    application.state.db_error
                    or "Database is currently unavailable."
                ),
                code=code,
            )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting %s v%s (%s, db=%s, storage=%s)",
            resolved_settings.app_name,
            resolved_settings.app_version,
            resolved_settings.environment,
            resolved_settings.database_engine_name,
            blob_storage.mode,
        )
        ensure_temp_dir_ready()
        ensure_database_ready()
        if resolved_settings.resolved_temp_dir.exists():
            cleanup_expired_temp_files(
                resolved_settings.resolved_temp_dir,
                resolved_settings.temp_file_ttl_seconds,
            )
        yield
        if resolved_settings.resolved_temp_dir.exists():
            cleanup_expired_temp_files(
                resolved_settings.resolved_temp_dir,
                resolved_settings.temp_file_ttl_seconds,
            )
        if engine is not None:
            engine.dispose()
        logger.info("Shutdown complete for %s", resolved_settings.app_name)

    application.router.lifespan_context = lifespan

    startup_errors: List[str] = []
    if initial_db_error:
        startup_errors.append(initial_db_error)
    if initial_storage_error:
        startup_errors.append(initial_storage_error)

    application.state.settings = resolved_settings
    application.state.db_engine = engine
    application.state.session_factory = session_factory
    application.state.db_initialized = False
    application.state.db_error = initial_db_error
    application.state.storage_error = initial_storage_error
    application.state.startup_errors = startup_errors
    application.state.ensure_database_ready = ensure_database_ready
    application.state.require_database_ready = require_database_ready

    file_service = FileProcessingBoundaryService(resolved_settings)
    workbook_service = WorkbookService()
    application.state.blob_storage = blob_storage
    application.state.file_service = file_service
    application.state.workbook_service = workbook_service
    application.state.workspace_service = WorkspaceService(
        settings=resolved_settings,
        file_service=file_service,
        workbook_service=workbook_service,
        session_factory=session_factory,
        blob_storage=blob_storage,
    )

    # Attempt non-fatal initialization so serverless cold starts prepare local SQLite
    # immediately while missing/unreachable production Postgres degrades gracefully.
    ensure_temp_dir_ready()
    ensure_database_ready()
    if application.state.db_error and application.state.db_error not in application.state.startup_errors:
        application.state.startup_errors.append(application.state.db_error)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        headers_ctx = (
            _VercelHeadersContext(headers=dict(request.headers)).use()
            if _VercelHeadersContext is not None
            else nullcontext()
        )
        try:
            with headers_ctx:
                response = await call_next(request)
            elapsed_ms = (time.perf_counter() - start) * 1000
            response.headers["X-Request-ID"] = req_id
            logger.info(
                "%s %s -> %d (%.1f ms)",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
            )
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(application)
    application.include_router(api_router)

    return application


app = create_app()
