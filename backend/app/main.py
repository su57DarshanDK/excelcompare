"""EXCELCOMPARE FastAPI application factory and ASGI entrypoint."""

from contextlib import asynccontextmanager
import logging
import time
from typing import AsyncIterator, Optional
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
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

logger = logging.getLogger(__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    engine = create_db_engine(resolved_settings)
    session_factory = create_session_factory(engine)
    db_initialized = {"done": False}

    def ensure_runtime_ready() -> None:
        if not db_initialized["done"]:
            init_db(engine)
            resolved_settings.resolved_temp_dir.mkdir(parents=True, exist_ok=True)
            db_initialized["done"] = True

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting %s v%s (%s, db=%s, storage=%s)",
            resolved_settings.app_name,
            resolved_settings.app_version,
            resolved_settings.environment,
            resolved_settings.database_engine_name,
            resolved_settings.storage_backend_mode,
        )
        ensure_runtime_ready()
        cleanup_expired_temp_files(
            resolved_settings.resolved_temp_dir,
            resolved_settings.temp_file_ttl_seconds,
        )
        yield
        cleanup_expired_temp_files(
            resolved_settings.resolved_temp_dir,
            resolved_settings.temp_file_ttl_seconds,
        )
        engine.dispose()
        logger.info("Shutdown complete for %s", resolved_settings.app_name)

    application = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Enterprise-grade Excel period comparison and audit reporting platform."
        ),
        debug=resolved_settings.debug,
        lifespan=lifespan,
    )

    application.state.settings = resolved_settings
    application.state.db_engine = engine
    application.state.session_factory = session_factory
    blob_storage = create_blob_storage_backend(
        base_temp_dir=resolved_settings.resolved_temp_dir,
        blob_read_write_token=resolved_settings.blob_read_write_token,
    )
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

    # Guarantee DB schema & temp dir exist even in serverless invocations where lifespan is skipped.
    ensure_runtime_ready()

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
        try:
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
