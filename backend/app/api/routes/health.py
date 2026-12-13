"""System health and readiness endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.core.config import Settings
from app.database.session import check_db_health
from app.schemas.health import (
    DatabaseHealth,
    HealthResponse,
    UploadPolicySummary,
)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend and SQLite health",
)
async def get_health(request: Request) -> HealthResponse:
    """Return operational status of the API, SQLite database, and upload policy."""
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
            engine="sqlite",
        ),
        upload_policy=UploadPolicySummary(
            max_upload_size_mb=settings.max_upload_size_mb,
            allowed_extensions=sorted(settings.allowed_extensions_set),
            source_files_immutable=True,
            auto_cleanup_enabled=True,
        ),
    )
