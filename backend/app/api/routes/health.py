"""System health and readiness endpoint."""

from datetime import datetime, timezone
from typing import List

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
    """Return operational status of the API, database, storage mode, and readiness diagnostics."""
    settings: Settings = request.app.state.settings
    has_request_oidc = bool((request.headers.get("x-vercel-oidc-token") or "").strip())

    db_configured = settings.database_configured
    db_engine = getattr(request.app.state, "db_engine", None)
    ensure_db_ready = getattr(request.app.state, "ensure_database_ready", None)

    if (
        db_configured
        and db_engine is not None
        and not getattr(request.app.state, "db_initialized", False)
        and callable(ensure_db_ready)
    ):
        ensure_db_ready()

    db_ok = bool(db_configured and db_engine is not None and check_db_health(db_engine))
    postgres_configured = settings.has_valid_postgres_config
    postgres_reachable = bool(postgres_configured and db_ok)

    blob_configured = settings.has_blob_credentials(has_request_oidc_token=has_request_oidc)
    blob_auth_mode = settings.resolve_blob_auth_mode(has_request_oidc_token=has_request_oidc)

    if blob_configured:
        storage_mode = "vercel_blob"
        storage_configured = True
    elif settings.is_production:
        storage_mode = "unconfigured"
        storage_configured = False
    else:
        storage_mode = "local_temp"
        storage_configured = True

    errors: List[str] = settings.configuration_errors(
        has_request_oidc_token=has_request_oidc
    )
    db_state_error = getattr(request.app.state, "db_error", None)
    if db_configured and not db_ok:
        errors.append(db_state_error or "Database is configured but unreachable.")
    elif db_state_error and db_state_error not in errors:
        errors.append(db_state_error)

    configuration_errors = list(dict.fromkeys(errors))

    if settings.is_production:
        is_healthy = (
            postgres_configured
            and postgres_reachable
            and blob_configured
            and not configuration_errors
        )
    else:
        is_healthy = db_ok and not configuration_errors

    if settings.is_production and not db_configured:
        db_status = "unconfigured"
    elif db_ok:
        db_status = "connected"
    else:
        db_status = "error"

    return HealthResponse(
        status="ok" if is_healthy else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        phase="Phase 1 - Foundation",
        timestamp=datetime.now(timezone.utc),
        database=DatabaseHealth(
            status=db_status,
            engine=settings.database_engine_name,
        ),
        storage=StorageHealth(
            mode=storage_mode,
            configured=storage_configured,
            auth_mode=blob_auth_mode,
            direct_upload_enabled=settings.direct_upload_enabled,
            direct_upload_threshold_mb=settings.direct_blob_upload_threshold_mb,
        ),
        upload_policy=UploadPolicySummary(
            max_upload_size_mb=settings.max_upload_size_mb,
            allowed_extensions=sorted(settings.allowed_extensions_set),
            source_files_immutable=True,
            auto_cleanup_enabled=True,
        ),
        postgres_configured=postgres_configured,
        postgres_reachable=postgres_reachable,
        blob_configured=blob_configured,
        configuration_errors=configuration_errors,
    )
