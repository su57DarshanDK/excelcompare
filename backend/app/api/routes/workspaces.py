"""Phase 2 workspace, workbook upload, inspection, preview, and config endpoints."""

from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Body, File, Form, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse

from app.schemas.comparison import (
    AutoCompareRequest,
    AutoCompareResponse,
    ColumnMutationResponse,
    CompareExecutionRequest,
    ComparisonRecord,
    ComparisonSummaryResponse,
    ExportFilter,
    PaginatedComparisonResultsResponse,
    PrintReportDataResponse,
    ResultMutationResponse,
)
from app.schemas.workspace import (
    ConfigurationValidationResponse,
    MappingSuggestionsResponse,
    RegisterBlobWorkbookRequest,
    SheetsListResponse,
    StagedWorkbookSummary,
    WorkbookDeleteResponse,
    WorkbookSlot,
    WorkspaceConfigurationRequest,
    WorkspaceCreateResponse,
    WorkspaceWorkbooksResponse,
    WorksheetPreviewResponse,
)
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["Workspaces & Workbooks"])


def _get_workspace_service(request: Request) -> WorkspaceService:
    require_db = getattr(request.app.state, "require_database_ready", None)
    if callable(require_db):
        require_db()
    return request.app.state.workspace_service


@router.post(
    "",
    response_model=WorkspaceCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an isolated temporary comparison workspace",
)
async def create_workspace(request: Request) -> WorkspaceCreateResponse:
    """Create a secure temporary workspace identified by an opaque ID."""
    service = _get_workspace_service(request)
    return service.create_workspace()


@router.post(
    "/{workspace_id}/workbooks",
    response_model=StagedWorkbookSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and inspect an Excel workbook into file_a or file_b",
)
async def upload_workbook(
    request: Request,
    workspace_id: str,
    slot: WorkbookSlot = Form(..., description="Target upload slot: file_a or file_b."),
    file: UploadFile = File(..., description="Excel workbook (.xlsx or .xls)."),
) -> StagedWorkbookSummary:
    """Validate, stage read-only, and inspect an uploaded Excel workbook."""
    service = _get_workspace_service(request)
    content = await file.read()
    filename = file.filename or ""
    return service.upload_workbook(
        workspace_id=workspace_id,
        slot=slot,
        filename=filename,
        content=content,
    )


@router.post(
    "/{workspace_id}/workbooks/from-blob",
    response_model=StagedWorkbookSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Validate and register a workbook uploaded to private Vercel Blob storage",
)
async def register_workbook_from_blob(
    request: Request,
    workspace_id: str,
    payload: RegisterBlobWorkbookRequest,
) -> StagedWorkbookSummary:
    """Verify private Vercel Blob content, extract worksheets, and stage workspace metadata."""
    service = _get_workspace_service(request)
    return service.upload_workbook_from_blob(
        workspace_id=workspace_id,
        slot=payload.slot,
        blob_url=payload.blob_url,
        filename=payload.original_filename,
        expected_size=payload.size_bytes,
    )


@router.get(
    "/{workspace_id}/workbooks",
    response_model=WorkspaceWorkbooksResponse,
    summary="List staged workbooks and saved configuration in a workspace",
)
async def get_workspace_workbooks(
    request: Request, workspace_id: str
) -> WorkspaceWorkbooksResponse:
    """Return metadata for staged File A and File B workbooks."""
    service = _get_workspace_service(request)
    return service.get_workspace_workbooks(workspace_id)


@router.get(
    "/{workspace_id}/workbooks/{workbook_id}/sheets",
    response_model=SheetsListResponse,
    summary="Get worksheets and header metadata for a staged workbook",
)
async def get_workbook_sheets(
    request: Request, workspace_id: str, workbook_id: str
) -> SheetsListResponse:
    """Return all worksheets and header diagnostics for a staged workbook."""
    service = _get_workspace_service(request)
    workbook, sheets = service.get_workbook_sheets(workspace_id, workbook_id)
    return SheetsListResponse(
        workspace_id=workspace_id,
        workbook_id=workbook_id,
        original_filename=workbook.original_filename,
        sheets=sheets,
    )


@router.get(
    "/{workspace_id}/workbooks/{workbook_id}/preview",
    response_model=WorksheetPreviewResponse,
    summary="Get paginated actual Excel rows for worksheet preview",
)
async def get_workbook_preview(
    request: Request,
    workspace_id: str,
    workbook_id: str,
    sheet_name: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    search: str = Query(default="", max_length=120),
) -> WorksheetPreviewResponse:
    """Return paginated records from the selected worksheet of a staged workbook."""
    service = _get_workspace_service(request)
    return service.get_workbook_preview(
        workspace_id=workspace_id,
        workbook_id=workbook_id,
        sheet_name=sheet_name,
        page=page,
        page_size=page_size,
        search=search,
    )


@router.get(
    "/{workspace_id}/mapping-suggestions",
    response_model=MappingSuggestionsResponse,
    summary="Generate normalized header mapping suggestions across File A and File B",
)
async def get_mapping_suggestions(
    request: Request,
    workspace_id: str,
    sheet_a: Optional[str] = Query(default=None),
    sheet_b: Optional[str] = Query(default=None),
) -> MappingSuggestionsResponse:
    """Suggest column mappings based on normalized header names and flag ambiguity."""
    service = _get_workspace_service(request)
    return service.get_mapping_suggestions(
        workspace_id=workspace_id,
        sheet_a=sheet_a,
        sheet_b=sheet_b,
    )


@router.post(
    "/{workspace_id}/configuration",
    response_model=ConfigurationValidationResponse,
    summary="Validate and save worksheet, column mapping, ID, and field selections",
)
async def save_workspace_configuration(
    request: Request,
    workspace_id: str,
    payload: WorkspaceConfigurationRequest,
) -> ConfigurationValidationResponse:
    """Validate and persist comparison configuration without executing diff math."""
    service = _get_workspace_service(request)
    return service.save_configuration(workspace_id, payload)


@router.delete(
    "/{workspace_id}/workbooks/{workbook_id}",
    response_model=WorkbookDeleteResponse,
    summary="Remove a staged workbook from the workspace",
)
async def delete_workbook(
    request: Request, workspace_id: str, workbook_id: str
) -> WorkbookDeleteResponse:
    """Delete a staged workbook file and clear its slot metadata."""
    service = _get_workspace_service(request)
    return service.delete_workbook(workspace_id, workbook_id)


@router.post(
    "/{workspace_id}/compare",
    response_model=ComparisonSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute duplicate-aware comparison using saved configuration",
)
async def execute_comparison(
    request: Request,
    workspace_id: str,
    payload: Optional[CompareExecutionRequest] = Body(default=None),
) -> ComparisonSummaryResponse:
    """Execute Phase 3 comparison and persist auditable result artifacts."""
    service = _get_workspace_service(request)
    rules = payload.field_rules if payload is not None else None
    return service.execute_comparison(workspace_id, field_rules=rules)


@router.post(
    "/{workspace_id}/auto-compare",
    response_model=AutoCompareResponse,
    summary="Automatically detect matching column and compare Excel File 1 vs Excel File 2",
)
async def auto_compare_workbooks(
    request: Request,
    workspace_id: str,
    payload: Optional[AutoCompareRequest] = Body(default=None),
) -> AutoCompareResponse:
    """One-click automatic comparison with optional matching-column fallback selection."""
    service = _get_workspace_service(request)
    return service.auto_compare(workspace_id, payload or AutoCompareRequest())


@router.delete(
    "/{workspace_id}/comparisons/{comparison_id}/results/{result_id}",
    response_model=ResultMutationResponse,
    summary="Remove a result row from comparison results and exports",
)
async def delete_comparison_result_row(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    result_id: str,
) -> ResultMutationResponse:
    """Delete a result row from comparison results only (source Excel files are untouched)."""
    service = _get_workspace_service(request)
    return service.delete_comparison_result(workspace_id, comparison_id, result_id)


@router.post(
    "/{workspace_id}/comparisons/{comparison_id}/results/{result_id}/restore",
    response_model=ResultMutationResponse,
    summary="Undo deletion of a comparison result row",
)
async def restore_comparison_result_row(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    result_id: str,
) -> ResultMutationResponse:
    """Restore a previously deleted result row into comparison results and exports."""
    service = _get_workspace_service(request)
    return service.restore_comparison_result(workspace_id, comparison_id, result_id)


@router.delete(
    "/{workspace_id}/comparisons/{comparison_id}/columns",
    response_model=ColumnMutationResponse,
    summary="Remove a column header and its values from comparison results and exports",
)
async def delete_comparison_column(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    column_name: str = Query(..., min_length=1, max_length=150),
) -> ColumnMutationResponse:
    """Delete a non-protected column from results only (SL No. and File A Row No. are protected)."""
    service = _get_workspace_service(request)
    return service.delete_comparison_column(workspace_id, comparison_id, column_name)


@router.post(
    "/{workspace_id}/comparisons/{comparison_id}/columns/restore",
    response_model=ColumnMutationResponse,
    summary="Undo column deletion and restore original header, values, and position",
)
async def restore_comparison_column(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    column_name: str = Query(..., min_length=1, max_length=150),
) -> ColumnMutationResponse:
    """Restore a previously deleted column to its original position across results and exports."""
    service = _get_workspace_service(request)
    return service.restore_comparison_column(workspace_id, comparison_id, column_name)


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}",
    response_model=ComparisonSummaryResponse,
    summary="Get comparison summary, configuration snapshot, and duplicate groups",
)
async def get_comparison_summary(
    request: Request, workspace_id: str, comparison_id: str
) -> ComparisonSummaryResponse:
    """Return comparison summary and configuration metadata."""
    service = _get_workspace_service(request)
    return service.get_comparison_summary(workspace_id, comparison_id)


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}/results",
    response_model=PaginatedComparisonResultsResponse,
    summary="Get paginated, filterable, sortable comparison results",
)
async def get_comparison_results(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    classification: Optional[str] = Query(
        default=None,
        description="Filter by ALL, MATCHED, CHANGED, MISSING, NEW, INVALID, or DUPLICATE.",
    ),
    duplicate_only: bool = Query(default=False),
    search: str = Query(default="", max_length=150),
    sort_by: Optional[str] = Query(default=None, max_length=120),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> PaginatedComparisonResultsResponse:
    """Return paginated comparison records with sequential sl_no and immutable file_a_row."""
    service = _get_workspace_service(request)
    return service.get_comparison_results(
        workspace_id=workspace_id,
        comparison_id=comparison_id,
        classification=classification,
        duplicate_only=duplicate_only,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}/results/{result_id}",
    response_model=ComparisonRecord,
    summary="Get complete audit details for an individual comparison record",
)
async def get_comparison_result_detail(
    request: Request, workspace_id: str, comparison_id: str, result_id: str
) -> ComparisonRecord:
    """Return full source-row audit details for an individual result ID."""
    service = _get_workspace_service(request)
    return service.get_comparison_result_detail(
        workspace_id, comparison_id, result_id
    )


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}/export/xlsx",
    summary="Download formatted Excel workbook of File A missing records",
)
async def export_comparison_xlsx(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    classification: ExportFilter = Query(default=ExportFilter.MISSING),
    search: str = Query(default="", max_length=150),
    sort_by: Optional[str] = Query(default=None, max_length=120),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> StreamingResponse:
    """Stream an OpenPyXL .xlsx workbook exporting only File A missing records."""
    service = _get_workspace_service(request)
    content, filename = service.export_comparison_xlsx(
        workspace_id,
        comparison_id,
        export_filter=classification,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return StreamingResponse(
        BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}/export/pdf",
    summary="Download formatted ReportLab PDF of File A missing records",
)
async def export_comparison_pdf(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    classification: ExportFilter = Query(default=ExportFilter.MISSING),
    search: str = Query(default="", max_length=150),
    sort_by: Optional[str] = Query(default=None, max_length=120),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> StreamingResponse:
    """Stream a ReportLab A4 landscape PDF exporting only File A missing records."""
    service = _get_workspace_service(request)
    content, filename = service.export_comparison_pdf(
        workspace_id,
        comparison_id,
        export_filter=classification,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return StreamingResponse(
        BytesIO(content),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/{workspace_id}/comparisons/{comparison_id}/export/print-data",
    response_model=PrintReportDataResponse,
    summary="Get structured Missing Records payload for browser Print / Save-as-PDF",
)
async def get_comparison_print_data(
    request: Request,
    workspace_id: str,
    comparison_id: str,
    classification: ExportFilter = Query(default=ExportFilter.MISSING),
    search: str = Query(default="", max_length=150),
    sort_by: Optional[str] = Query(default=None, max_length=120),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> PrintReportDataResponse:
    """Return structured missing-records payload for browser print layout."""
    service = _get_workspace_service(request)
    return service.get_print_report_data(
        workspace_id,
        comparison_id,
        export_filter=classification,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
