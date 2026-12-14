"""Health check response schemas."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


class StorageHealth(BaseModel):
    """Temporary file processing metadata."""

    mode: str = Field(
        default="local_temp",
        description="Active storage mode (temporary local workspace only).",
    )
    temporary_only: bool = Field(
        default=True,
        description="Guarantee that uploaded files are processed temporarily with no persistent DB or Blob storage.",
    )
    ttl_seconds: int = Field(
        default=900,
        description="Temporary workspace time-to-live before automatic cleanup.",
    )


class UploadPolicySummary(BaseModel):
    """Active upload security constraints exposed to the client."""

    max_upload_size_mb: int = Field(..., description="Maximum permitted file size in MB.")
    max_combined_upload_size_mb: int = Field(
        default=50,
        description="Maximum combined File A + File B payload size in MB for stateless comparison.",
    )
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
        default="Stateless Temporary Processing",
        description="Current platform runtime mode.",
    )
    timestamp: datetime = Field(..., description="Current UTC server timestamp.")
    storage: StorageHealth
    upload_policy: UploadPolicySummary
