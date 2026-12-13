"""Health check response schemas."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """Database connectivity status."""

    status: str = Field(..., description="Database health state (connected/error).")
    engine: str = Field(..., description="Database dialect (sqlite or postgresql).")


class StorageHealth(BaseModel):
    """Private file storage runtime metadata."""

    mode: str = Field(..., description="Storage backend mode (vercel_blob or local_temp).")
    direct_upload_enabled: bool = Field(
        default=False,
        description="Whether >4MB files use private direct-to-Blob upload on Vercel.",
    )
    direct_upload_threshold_mb: int = Field(
        default=4,
        description="Threshold above which client uploads use direct-to-Blob.",
    )


class UploadPolicySummary(BaseModel):
    """Active upload security constraints exposed to the client."""

    max_upload_size_mb: int = Field(..., description="Maximum permitted file size in MB.")
    allowed_extensions: List[str] = Field(
        ..., description="Permitted Excel extensions."
    )
    source_files_immutable: bool = Field(
        default=True,
        description="Guarantee that original uploaded workbooks are never modified.",
    )
    auto_cleanup_enabled: bool = Field(
        default=True,
        description="Whether temporary workspaces are automatically purged.",
    )


class HealthResponse(BaseModel):
    """Response payload for GET /api/health."""

    status: str = Field(..., description="Overall service status: ok or degraded.")
    service: str = Field(..., description="Application name.")
    version: str = Field(..., description="Application semantic version.")
    environment: str = Field(..., description="Active runtime environment.")
    phase: str = Field(
        default="Phase 1 - Foundation",
        description="Current platform implementation phase.",
    )
    timestamp: datetime = Field(..., description="Current UTC server timestamp.")
    database: DatabaseHealth
    upload_policy: UploadPolicySummary
    storage: StorageHealth | None = None
