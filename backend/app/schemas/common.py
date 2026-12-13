"""Common API schemas including standardized error envelopes."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Granular validation or processing failure detail."""

    field: Optional[str] = Field(default=None, description="Field or parameter name.")
    issue: str = Field(..., description="Human-readable description of the issue.")


class ErrorResponse(BaseModel):
    """Standardized structured error response returned by all endpoints."""

    status: str = Field(default="error")
    code: str = Field(..., description="Machine-readable error code.")
    message: str = Field(..., description="Summary error message.")
    details: List[ErrorDetail] = Field(default_factory=list)
    request_id: str = Field(..., description="Correlation ID for log tracing.")
    timestamp: datetime = Field(..., description="UTC timestamp of the error.")
