"""System health and readiness endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.database.session import check_db_health
from app.schemas.health import (
    DatabaseHealth,
    HealthResponse,
    StorageHealth,
    UploadPolicySummary,
)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend, database, and private storage health",
)
async def get_health(request: Request) -> HealthResponse:
    """Return operational status of the API, database, storage mode, and upload policy."""
    settings: Settings = request.app.state.settings
    db_ok = check_db_health(request.app.state.db_engine)

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        phase="Phase 1 - Foundation",
        timestamp=datetime.now(timezone.utc),
        database=DatabaseHealth(
            status="connected" if db_ok else "error",
            engine=settings.database_engine_name,
        ),
        storage=StorageHealth(
            mode=settings.storage_backend_mode,
            direct_upload_enabled=settings.direct_upload_enabled,
            direct_upload_threshold_mb=settings.direct_blob_upload_threshold_mb,
        ),
        upload_policy=UploadPolicySummary(
            max_upload_size_mb=settings.max_upload_size_mb,
            allowed_extensions=sorted(settings.allowed_extensions_set),
            source_files_immutable=True,
            auto_cleanup_enabled=True,
        ),
    )
