"""Genuinely stateless upload inspection, comparison, and export endpoints for Vercel serverless."""

from io import BytesIO
from typing import Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.schemas.comparison import (
    AutoCompareRequest,
    StatelessCompareResponse,
    StatelessExportRequest,
)
from app.schemas.workspace import StagedWorkbookSummary, WorkbookSlot
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/stateless", tags=["Stateless Comparison"])


def _get_workspace_service(request: Request) -> WorkspaceService:
    return request.app.state.workspace_service


@router.post(
    "/inspect",
    response_model=StagedWorkbookSummary,
    summary="Validate and inspect an Excel workbook without persisting files on the server",
)
async def inspect_workbook_stateless(
    request: Request,
    slot: WorkbookSlot = Form(..., description="Target slot: file_a or file_b."),
    file: UploadFile = File(..., description="Excel workbook (.xlsx or .xls)."),
) -> StagedWorkbookSummary:
    """Validate format, size, and sheet headers in an isolated auto-cleaned scratch scope."""
    service = _get_workspace_service(request)
    content = await file.read()
    return service.inspect_workbook_stateless(
        slot=slot,
        filename=file.filename or "",
        content=content,
    )


@router.post(
    "/compare",
    response_model=StatelessCompareResponse,
    summary="Compare File A and File B in a single stateless serverless request",
)
async def auto_compare_stateless(
    request: Request,
    file_a: UploadFile = File(..., description="File A — Main / Master workbook."),
    file_b: UploadFile = File(..., description="File B — Secondary workbook."),
    file_a_sheet: Optional[str] = Form(default=None),
    file_b_sheet: Optional[str] = Form(default=None),
    identifier_column: Optional[str] = Form(default=None),
) -> StatelessCompareResponse:
    """Compare both workbooks in one invocation without relying on /tmp across requests."""
    service = _get_workspace_service(request)
    bytes_a = await file_a.read()
    bytes_b = await file_b.read()
    payload = AutoCompareRequest(
        file_a_sheet=file_a_sheet or None,
        file_b_sheet=file_b_sheet or None,
        identifier_column=identifier_column or None,
    )
    return service.auto_compare_stateless(
        file_a_name=file_a.filename or "",
        file_a_content=bytes_a,
        file_b_name=file_b.filename or "",
        file_b_content=bytes_b,
        payload=payload,
    )


@router.post(
    "/export/xlsx",
    summary="Download formatted Excel workbook from stateless comparison results",
)
async def export_stateless_xlsx(
    request: Request,
    payload: StatelessExportRequest,
) -> StreamingResponse:
    """Render OpenPyXL .xlsx export directly from the browser's current edited records."""
    service = _get_workspace_service(request)
    content, filename = service.export_stateless_xlsx(payload)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/export/pdf",
    summary="Download formatted PDF report from stateless comparison results",
)
async def export_stateless_pdf(
    request: Request,
    payload: StatelessExportRequest,
) -> StreamingResponse:
    """Render ReportLab A4 landscape PDF directly from the browser's current edited records."""
    service = _get_workspace_service(request)
    content, filename = service.export_stateless_pdf(payload)
    return StreamingResponse(
        BytesIO(content),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
