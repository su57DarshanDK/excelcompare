"""Comparison history endpoint reading persisted File A vs File B runs from SQLite."""

from fastapi import APIRouter, Query, Request

from app.schemas.comparison import ComparisonHistoryResponse
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/comparisons", tags=["Comparison History"])


@router.get(
    "/history",
    response_model=ComparisonHistoryResponse,
    summary="List historical File A vs File B comparisons from SQLite",
)
async def list_comparison_history(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> ComparisonHistoryResponse:
    """Return saved comparisons ordered newest-first (date/time, File A, File B, missing count)."""
    service: WorkspaceService = request.app.state.workspace_service
    return service.get_comparison_history(limit=limit)
