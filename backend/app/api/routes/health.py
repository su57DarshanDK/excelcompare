"""System health and readiness endpoint."""

from datetime import datetime, timezone
import os

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.schemas.health import HealthResponse, StorageHealth, UploadPolicySummary

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend readiness and temporary upload policy",
)
async def get_health(request: Request) -> HealthResponse:
    """Return operational status of the stateless API, temp storage mode, and upload policy."""
    settings: Settings = request.app.state.settings
    temp_dir = settings.resolved_temp_dir
    try:
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_ready = temp_dir.is_dir() and os.access(temp_dir, os.W_OK)
    except OSError:
        temp_ready = False

    return HealthResponse(
        status="ok" if temp_ready else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        phase="Stateless Temporary Processing",
        timestamp=datetime.now(timezone.utc),
        storage=StorageHealth(
            mode=settings.storage_backend_mode,
            temporary_only=True,
            ttl_seconds=settings.temp_file_ttl_seconds,
        ),
        upload_policy=UploadPolicySummary(
            max_upload_size_mb=settings.effective_max_upload_size_mb,
            max_combined_upload_size_mb=settings.effective_max_combined_upload_size_mb,
            allowed_extensions=sorted(settings.allowed_extensions_set),
            source_files_immutable=True,
            auto_cleanup_enabled=True,
        ),
    )
