"""Secure, opaque temporary comparison workspace manager."""

from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import re
import shutil
from typing import Dict, List, Optional
import uuid

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from app.comparison.comparison_orchestrator import ComparisonOrchestrator
from app.core.config import Settings
from app.core.exceptions import (
    NotFoundAppError,
    ValidationAppError,
    WorkspaceExpiredError,
)
from app.core.security import (
    build_upload_failure_diagnostics,
    cleanup_expired_temp_files,
)
from app.exporters.excel_exporter import (
    ExcelComparisonExporter,
    filter_comparison_records,
)
from app.exporters.pdf_exporter import PdfComparisonExporter
from app.models.comparison_job import ComparisonJob
from app.schemas.common import ErrorDetail
from app.schemas.comparison import (
    ComparisonRecord,
    ComparisonResult,
    ComparisonSummaryResponse,
    ExportFilter,
    FieldComparisonRules,
    IdentifierMode,
    PaginatedComparisonResultsResponse,
    PrintReportDataResponse,
)
from app.schemas.workspace import (
    ConfigurationValidationResponse,
    MappingSuggestionsResponse,
    StagedWorkbookSummary,
    WorkbookDeleteResponse,
    WorkbookSlot,
    WorkspaceConfigurationRequest,
    WorkspaceCreateResponse,
    WorkspaceWorkbooksResponse,
    WorksheetPreviewResponse,
    WorksheetSummary,
)
from app.services.file_service import FileProcessingBoundaryService
from app.services.workbook_service import WorkbookService

logger = logging.getLogger(__name__)

_OPAQUE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class _StoredWorkbookRecord(BaseModel):
    summary: StagedWorkbookSummary
    staged_filename: str


class _WorkspaceMetadata(BaseModel):
    workspace_id: str
    created_at: datetime
    expires_at: datetime
    workbooks: Dict[str, Optional[_StoredWorkbookRecord]] = Field(
        default_factory=lambda: {
            WorkbookSlot.FILE_A.value: None,
            WorkbookSlot.FILE_B.value: None,
        }
    )
    configuration: Optional[WorkspaceConfigurationRequest] = None


class WorkspaceService:
    """Manages isolated temporary workspaces using opaque IDs with zero path exposure."""

    def __init__(
        self,
        settings: Settings,
        file_service: FileProcessingBoundaryService,
        workbook_service: WorkbookService,
        comparison_orchestrator: Optional[ComparisonOrchestrator] = None,
        session_factory: Optional[sessionmaker[Session]] = None,
        excel_exporter: Optional[ExcelComparisonExporter] = None,
        pdf_exporter: Optional[PdfComparisonExporter] = None,
    ) -> None:
        self._settings = settings
        self._file_service = file_service
        self._workbook_service = workbook_service
        self._orchestrator = comparison_orchestrator or ComparisonOrchestrator()
        self._session_factory = session_factory
        self._excel_exporter = excel_exporter or ExcelComparisonExporter()
        self._pdf_exporter = pdf_exporter or PdfComparisonExporter()

    def create_workspace(self) -> WorkspaceCreateResponse:
        """Provision a fresh isolated workspace directory with TTL expiration."""
        base_dir = self._settings.resolved_temp_dir
        base_dir.mkdir(parents=True, exist_ok=True)
        cleanup_expired_temp_files(base_dir, self._settings.temp_file_ttl_seconds)

        workspace_id = f"ws_{uuid.uuid4().hex[:16]}"
        ws_dir = base_dir / workspace_id
        ws_dir.mkdir(parents=True, exist_ok=False)
        try:
            os.chmod(ws_dir, 0o700)
        except OSError:
            pass

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=self._settings.temp_file_ttl_seconds)

        meta = _WorkspaceMetadata(
            workspace_id=workspace_id,
            created_at=now,
            expires_at=expires_at,
        )
        self._save_meta(ws_dir, meta)
        logger.info("Created opaque workspace %s (ttl=%ds)", workspace_id, self._settings.temp_file_ttl_seconds)

        return WorkspaceCreateResponse(
            workspace_id=workspace_id,
            created_at=now,
            expires_at=expires_at,
            ttl_seconds=self._settings.temp_file_ttl_seconds,
        )

    def upload_workbook(
        self,
        workspace_id: str,
        slot: WorkbookSlot,
        filename: str,
        content: bytes,
    ) -> StagedWorkbookSummary:
        """Validate, stage, and inspect a workbook uploaded into file_a or file_b."""
        ws_dir, meta = self._load_workspace(workspace_id)
        payload = self._file_service.validate_upload(filename, content)

        workbook_id = f"wb_{uuid.uuid4().hex[:16]}"
        staged_filename = f"{workbook_id}{payload.file_extension}"
        staged_path = ws_dir / staged_filename
        staged_path.write_bytes(payload.content)

        try:
            sheets = self._workbook_service.inspect_workbook(
                staged_path, payload.extension
            )
        except Exception as exc:
            diag = build_upload_failure_diagnostics(
                filename=payload.safe_filename,
                content=content,
                stage="workbook_inspection",
                exc=exc,
            )
            logger.warning("Workbook inspection failed diagnostics=%s", diag)
            staged_path.unlink(missing_ok=True)
            raise

        # Remove previous staged workbook if replacing an existing slot
        previous = meta.workbooks.get(slot.value)
        if previous is not None:
            old_path = ws_dir / previous.staged_filename
            old_path.unlink(missing_ok=True)

        workbook_warnings: List[str] = list(payload.warnings)
        if not sheets:
            workbook_warnings.append("Workbook contains no readable worksheets.")
        elif all(sheet.is_empty for sheet in sheets):
            workbook_warnings.append("All worksheets in this workbook appear empty.")

        summary = StagedWorkbookSummary(
            workbook_id=workbook_id,
            slot=slot,
            original_filename=payload.safe_filename,
            extension=payload.extension,
            declared_extension=payload.declared_extension,
            detected_format=payload.extension,
            size_bytes=payload.size_bytes,
            sha256_digest=payload.sha256_digest,
            uploaded_at=datetime.now(timezone.utc),
            sheet_count=len(sheets),
            selected_sheet=sheets[0].name if sheets else None,
            sheets=sheets,
            warnings=workbook_warnings,
        )

        meta.workbooks[slot.value] = _StoredWorkbookRecord(
            summary=summary,
            staged_filename=staged_filename,
        )
        # Invalidate prior configuration when a workbook changes
        meta.configuration = None
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return summary

    def get_workspace_workbooks(self, workspace_id: str) -> WorkspaceWorkbooksResponse:
        """Return metadata for staged workbooks without exposing internal paths."""
        _ws_dir, meta = self._load_workspace(workspace_id)
        return WorkspaceWorkbooksResponse(
            workspace_id=meta.workspace_id,
            created_at=meta.created_at,
            expires_at=meta.expires_at,
            workbooks={
                WorkbookSlot.FILE_A.value: (
                    meta.workbooks[WorkbookSlot.FILE_A.value].summary
                    if meta.workbooks.get(WorkbookSlot.FILE_A.value)
                    else None
                ),
                WorkbookSlot.FILE_B.value: (
                    meta.workbooks[WorkbookSlot.FILE_B.value].summary
                    if meta.workbooks.get(WorkbookSlot.FILE_B.value)
                    else None
                ),
            },
            configuration=meta.configuration,
        )

    def get_workbook_sheets(
        self, workspace_id: str, workbook_id: str
    ) -> tuple[StagedWorkbookSummary, List[WorksheetSummary]]:
        """Return worksheet summaries for a staged workbook."""
        _ws_dir, _meta, record = self._find_workbook(workspace_id, workbook_id)
        return record.summary, record.summary.sheets

    def get_workbook_preview(
        self,
        workspace_id: str,
        workbook_id: str,
        sheet_name: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
        search: str = "",
    ) -> WorksheetPreviewResponse:
        """Return a paginated slice of real Excel records from the staged workbook."""
        ws_dir, meta, record = self._find_workbook(workspace_id, workbook_id)
        staged_path = ws_dir / record.staged_filename
        if not staged_path.exists():
            raise NotFoundAppError(
                message="Staged workbook could not be located in workspace.",
                code="WORKBOOK_NOT_FOUND",
            )

        summary, rows, total_records, filtered_records = (
            self._workbook_service.get_sheet_preview(
                file_path=staged_path,
                extension=record.summary.detected_format or record.summary.extension,
                sheet_name=sheet_name,
                page=page,
                page_size=page_size,
                search=search,
            )
        )
        total_pages = max(1, (filtered_records + page_size - 1) // page_size)
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return WorksheetPreviewResponse(
            workspace_id=workspace_id,
            workbook_id=workbook_id,
            slot=record.summary.slot,
            sheet_name=summary.name,
            page=min(page, total_pages),
            page_size=page_size,
            total_records=total_records,
            filtered_records=filtered_records,
            total_pages=total_pages,
            total_columns=summary.column_count,
            columns=summary.headers,
            rows=rows,
            warnings=summary.warnings,
        )

    def get_mapping_suggestions(
        self,
        workspace_id: str,
        sheet_a: Optional[str] = None,
        sheet_b: Optional[str] = None,
    ) -> MappingSuggestionsResponse:
        """Suggest column pairings across selected worksheets of File A and File B."""
        _ws_dir, meta = self._load_workspace(workspace_id)
        rec_a = meta.workbooks.get(WorkbookSlot.FILE_A.value)
        rec_b = meta.workbooks.get(WorkbookSlot.FILE_B.value)

        if rec_a is None or rec_b is None:
            raise ValidationAppError(
                message="Both File A and File B must be uploaded before generating column mapping suggestions.",
                code="MISSING_WORKBOOKS",
            )

        summary_a = self._resolve_sheet_summary(rec_a.summary, sheet_a)
        summary_b = self._resolve_sheet_summary(rec_b.summary, sheet_b)
        return self._workbook_service.suggest_column_mappings(
            workspace_id=workspace_id,
            sheet_a_summary=summary_a,
            sheet_b_summary=summary_b,
        )

    def save_configuration(
        self,
        workspace_id: str,
        config: WorkspaceConfigurationRequest,
    ) -> ConfigurationValidationResponse:
        """Validate worksheet selections, mappings, identifiers, and comparison fields."""
        ws_dir, meta = self._load_workspace(workspace_id)
        rec_a = meta.workbooks.get(WorkbookSlot.FILE_A.value)
        rec_b = meta.workbooks.get(WorkbookSlot.FILE_B.value)

        if rec_a is None or rec_b is None:
            raise ValidationAppError(
                message="Both November / File A and December / File B must be uploaded before saving configuration.",
                code="MISSING_WORKBOOKS",
            )

        sheet_a = self._resolve_sheet_summary(rec_a.summary, config.file_a_sheet)
        sheet_b = self._resolve_sheet_summary(rec_b.summary, config.file_b_sheet)

        errors: List[ErrorDetail] = []
        warnings: List[str] = []

        if sheet_a.is_empty:
            errors.append(
                ErrorDetail(
                    field="file_a_sheet",
                    issue=f"Selected worksheet '{sheet_a.name}' in File A contains no populated records.",
                )
            )
        if sheet_b.is_empty:
            errors.append(
                ErrorDetail(
                    field="file_b_sheet",
                    issue=f"Selected worksheet '{sheet_b.name}' in File B contains no populated records.",
                )
            )

        headers_a = {col.key for col in sheet_a.headers}
        headers_b = {col.key for col in sheet_b.headers}

        seen_sources: set[str] = set()
        seen_targets: set[str] = set()
        mapped_source_to_target: Dict[str, str] = {}

        for idx, mapping in enumerate(config.column_mappings):
            if mapping.source_column not in headers_a:
                errors.append(
                    ErrorDetail(
                        field=f"column_mappings[{idx}].source_column",
                        issue=f"Column '{mapping.source_column}' does not exist in File A worksheet '{sheet_a.name}'.",
                    )
                )
            if mapping.target_column not in headers_b:
                errors.append(
                    ErrorDetail(
                        field=f"column_mappings[{idx}].target_column",
                        issue=f"Column '{mapping.target_column}' does not exist in File B worksheet '{sheet_b.name}'.",
                    )
                )
            if mapping.source_column in seen_sources:
                errors.append(
                    ErrorDetail(
                        field=f"column_mappings[{idx}].source_column",
                        issue=f"Duplicate mapping for File A column '{mapping.source_column}'.",
                    )
                )
            if mapping.target_column in seen_targets:
                errors.append(
                    ErrorDetail(
                        field=f"column_mappings[{idx}].target_column",
                        issue=f"File B column '{mapping.target_column}' is mapped more than once.",
                    )
                )

            seen_sources.add(mapping.source_column)
            seen_targets.add(mapping.target_column)
            mapped_source_to_target[mapping.source_column] = mapping.target_column

        # Validate identifier columns against mapped columns
        if config.identifier_mode == IdentifierMode.SINGLE and len(config.identifier_columns) != 1:
            errors.append(
                ErrorDetail(
                    field="identifier_columns",
                    issue="Single-column identification requires exactly one identifier column.",
                )
            )
        elif config.identifier_mode == IdentifierMode.COMPOSITE and len(config.identifier_columns) < 2:
            errors.append(
                ErrorDetail(
                    field="identifier_columns",
                    issue="Composite-key identification requires at least two identifier columns.",
                )
            )

        seen_id_cols: set[str] = set()
        for id_col in config.identifier_columns:
            if id_col in seen_id_cols:
                errors.append(
                    ErrorDetail(
                        field="identifier_columns",
                        issue=f"Duplicate identification column '{id_col}' selected.",
                    )
                )
            seen_id_cols.add(id_col)
            if id_col not in mapped_source_to_target:
                errors.append(
                    ErrorDetail(
                        field="identifier_columns",
                        issue=f"Identification column '{id_col}' must be mapped between File A and File B.",
                    )
                )

        # Validate comparison fields
        for comp_field in config.compared_fields:
            if comp_field not in mapped_source_to_target:
                errors.append(
                    ErrorDetail(
                        field="compared_fields",
                        issue=f"Comparison field '{comp_field}' must be mapped between File A and File B.",
                    )
                )
            if comp_field in seen_id_cols:
                errors.append(
                    ErrorDetail(
                        field="compared_fields",
                        issue=f"Column '{comp_field}' is an identification key and should not be listed as a compared attribute.",
                    )
                )

        if errors:
            raise ValidationAppError(
                message="Comparison configuration validation failed.",
                code="INVALID_CONFIGURATION",
                details=errors,
            )

        if not config.compared_fields:
            warnings.append(
                "No attribute comparison fields selected; comparison will evaluate record presence/identification only."
            )

        unmapped_a = len(headers_a - seen_sources)
        unmapped_b = len(headers_b - seen_targets)
        if unmapped_a > 0 or unmapped_b > 0:
            warnings.append(
                f"{unmapped_a} File A column(s) and {unmapped_b} File B column(s) remain unmapped and will be excluded."
            )

        meta.configuration = config
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return ConfigurationValidationResponse(
            status="valid",
            workspace_id=workspace_id,
            saved_at=datetime.now(timezone.utc),
            summary=config,
            warnings=warnings,
            ready_for_comparison=True,
        )

    def delete_workbook(
        self, workspace_id: str, workbook_id: str
    ) -> WorkbookDeleteResponse:
        """Remove a staged workbook from the workspace and delete its temp file."""
        ws_dir, meta, record = self._find_workbook(workspace_id, workbook_id)
        slot = record.summary.slot
        staged_path = ws_dir / record.staged_filename
        staged_path.unlink(missing_ok=True)

        meta.workbooks[slot.value] = None
        meta.configuration = None
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return WorkbookDeleteResponse(
            status="deleted",
            workspace_id=workspace_id,
            workbook_id=workbook_id,
            slot=slot,
        )

    def execute_comparison(
        self,
        workspace_id: str,
        field_rules: Optional[FieldComparisonRules] = None,
    ) -> ComparisonSummaryResponse:
        """Execute Phase 3 duplicate-aware comparison using saved configuration."""
        ws_dir, meta = self._load_workspace(workspace_id)
        rec_a = meta.workbooks.get(WorkbookSlot.FILE_A.value)
        rec_b = meta.workbooks.get(WorkbookSlot.FILE_B.value)

        if rec_a is None or rec_b is None:
            raise ValidationAppError(
                message="Both File A and File B workbooks must be uploaded before running comparison.",
                code="MISSING_WORKBOOKS",
            )
        if meta.configuration is None:
            raise ValidationAppError(
                message="Workspace configuration must be validated and saved before executing comparison.",
                code="CONFIGURATION_REQUIRED",
            )

        path_a = ws_dir / rec_a.staged_filename
        path_b = ws_dir / rec_b.staged_filename
        if not path_a.exists() or not path_b.exists():
            raise NotFoundAppError(
                message="Staged workbook files could not be located in workspace.",
                code="WORKBOOK_NOT_FOUND",
            )

        fmt_a = rec_a.summary.detected_format or rec_a.summary.extension
        fmt_b = rec_b.summary.detected_format or rec_b.summary.extension

        _sum_a, rows_a = self._workbook_service.read_sheet_rows(
            path_a, fmt_a, meta.configuration.file_a_sheet
        )
        _sum_b, rows_b = self._workbook_service.read_sheet_rows(
            path_b, fmt_b, meta.configuration.file_b_sheet
        )

        result = self._orchestrator.run(
            workspace_id=workspace_id,
            configuration=meta.configuration,
            rows_a=rows_a,
            rows_b=rows_b,
            field_rules=field_rules,
            baseline_filename=rec_a.summary.original_filename,
            target_filename=rec_b.summary.original_filename,
        )

        result_path = ws_dir / f"{result.comparison_id}.json"
        result_path.write_text(
            json.dumps(result.model_dump(mode="json")),
            encoding="utf-8",
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)
        self._persist_job_metadata(rec_a.summary, rec_b.summary, meta.configuration, result)

        return self._to_summary_response(result)

    def get_comparison_summary(
        self, workspace_id: str, comparison_id: str
    ) -> ComparisonSummaryResponse:
        """Return summary, configuration, diagnostics, and duplicate groups."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        return self._to_summary_response(result)

    def get_comparison_results(
        self,
        workspace_id: str,
        comparison_id: str,
        *,
        classification: Optional[str] = None,
        duplicate_only: bool = False,
        search: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedComparisonResultsResponse:
        """Return paginated, filterable ComparisonRecord items."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        records = result.results
        total_items = len(records)

        if classification and classification.upper() != "ALL":
            normalized_cls = classification.upper()
            if normalized_cls == "DUPLICATE":
                records = [r for r in records if r.duplicate_flags.is_duplicate]
            else:
                records = [r for r in records if r.classification.value == normalized_cls]

        if duplicate_only:
            records = [r for r in records if r.duplicate_flags.is_duplicate]

        search_term = search.strip().lower()
        if search_term:
            records = [
                r for r in records if self._record_matches_search(r, search_term)
            ]

        filtered_items = len(records)
        total_pages = max(1, (filtered_items + page_size - 1) // page_size)
        safe_page = min(page, total_pages)
        start = (safe_page - 1) * page_size
        end = start + page_size

        return PaginatedComparisonResultsResponse(
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            page=safe_page,
            page_size=page_size,
            total_items=total_items,
            filtered_items=filtered_items,
            total_pages=total_pages,
            items=records[start:end],
        )

    def get_comparison_result_detail(
        self, workspace_id: str, comparison_id: str, result_id: str
    ) -> ComparisonRecord:
        """Return full audit trail details for a single result_id."""
        self._validate_opaque_id(result_id, "result ID")
        result = self._load_comparison_result(workspace_id, comparison_id)
        for rec in result.results:
            if rec.result_id == result_id:
                return rec
        raise NotFoundAppError(
            message="Comparison record was not found.",
            code="RESULT_NOT_FOUND",
        )

    def _load_comparison_result(
        self, workspace_id: str, comparison_id: str
    ) -> ComparisonResult:
        self._validate_opaque_id(comparison_id, "comparison ID")
        ws_dir, _meta = self._load_workspace(workspace_id)
        result_path = ws_dir / f"{comparison_id}.json"
        if not result_path.exists():
            raise NotFoundAppError(
                message="Comparison result was not found in this workspace.",
                code="COMPARISON_NOT_FOUND",
            )
        return ComparisonResult.model_validate_json(
            result_path.read_text(encoding="utf-8")
        )

    def _to_summary_response(self, result: ComparisonResult) -> ComparisonSummaryResponse:
        return ComparisonSummaryResponse(
            comparison_id=result.comparison_id,
            workspace_id=result.workspace_id,
            status=result.status,
            baseline_filename=result.baseline_filename,
            target_filename=result.target_filename,
            disabled_comparison_fields=result.disabled_comparison_fields,
            summary=result.summary,
            configuration=result.configuration,
            field_rules=result.field_rules,
            diagnostics=result.diagnostics,
            duplicate_groups=result.duplicate_groups,
            created_at=result.created_at,
            algorithm_version=result.algorithm_version,
        )

    def export_comparison_xlsx(
        self,
        workspace_id: str,
        comparison_id: str,
        export_filter: ExportFilter = ExportFilter.ALL,
    ) -> tuple[bytes, str]:
        """Render Excel comparison workbook bytes from persisted comparison results."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        payload = self._excel_exporter.export_bytes(result, export_filter)
        safe_suffix = export_filter.value.lower()
        filename = f"excelcompare_{comparison_id}_{safe_suffix}.xlsx"
        return payload, filename

    def export_comparison_pdf(
        self,
        workspace_id: str,
        comparison_id: str,
        export_filter: ExportFilter = ExportFilter.ALL,
    ) -> tuple[bytes, str]:
        """Render PDF comparison report bytes from persisted comparison results."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        payload = self._pdf_exporter.export_bytes(result, export_filter)
        safe_suffix = export_filter.value.lower()
        filename = f"excelcompare_{comparison_id}_{safe_suffix}.pdf"
        return payload, filename

    def get_print_report_data(
        self,
        workspace_id: str,
        comparison_id: str,
        export_filter: ExportFilter = ExportFilter.ALL,
        max_records: int = 1000,
    ) -> PrintReportDataResponse:
        """Return structured print-ready payload for the browser Print / Save-as-PDF page."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        filtered = filter_comparison_records(result.results, export_filter)
        truncated = len(filtered) > max_records
        return PrintReportDataResponse(
            title=f"{result.baseline_filename or 'File A'} vs {result.target_filename or 'File B'}",
            comparison_id=result.comparison_id,
            workspace_id=result.workspace_id,
            generated_at=datetime.now(timezone.utc),
            comparison_created_at=result.created_at,
            algorithm_version=result.algorithm_version,
            baseline_filename=result.baseline_filename,
            target_filename=result.target_filename,
            classification_filter=export_filter,
            summary=result.summary,
            configuration=result.configuration,
            enabled_comparison_fields=list(result.configuration.get("compared_fields", [])),
            disabled_comparison_fields=result.disabled_comparison_fields,
            field_rules=result.field_rules,
            diagnostics=result.diagnostics,
            duplicate_groups=result.duplicate_groups,
            records=filtered[:max_records],
            total_matching_records=len(filtered),
            truncated=truncated,
        )

    def _record_matches_search(self, rec: ComparisonRecord, term: str) -> bool:
        if term in rec.original_key_display.lower() or term in rec.reason.lower():
            return True
        if rec.file_a_original and any(
            term in str(v).lower() for v in rec.file_a_original.values()
        ):
            return True
        if rec.file_b_original and any(
            term in str(v).lower() for v in rec.file_b_original.values()
        ):
            return True
        for diff in rec.field_differences:
            if (
                term in diff.field_name.lower()
                or term in diff.previous_value.lower()
                or term in diff.current_value.lower()
            ):
                return True
        return False

    def _persist_job_metadata(
        self,
        summary_a: StagedWorkbookSummary,
        summary_b: StagedWorkbookSummary,
        config: WorkspaceConfigurationRequest,
        result: ComparisonResult,
    ) -> None:
        if self._session_factory is None:
            return
        try:
            with self._session_factory() as session:
                job = ComparisonJob(
                    id=result.comparison_id,
                    title=f"{summary_a.original_filename} vs {summary_b.original_filename}",
                    status="completed",
                    baseline_filename=summary_a.original_filename,
                    baseline_sha256=summary_a.sha256_digest,
                    target_filename=summary_b.original_filename,
                    target_sha256=summary_b.sha256_digest,
                    identifier_mode=config.identifier_mode.value,
                    config_json=json.dumps(result.configuration),
                    total_baseline_records=result.summary.total_file_a_records,
                    total_target_records=result.summary.total_file_b_records,
                    matched_count=result.summary.matched_records,
                    missing_count=result.summary.missing_records,
                    new_count=result.summary.new_records,
                    changed_count=result.summary.changed_records,
                    duplicate_id_count=result.summary.duplicate_groups,
                    invalid_id_count=(
                        result.summary.invalid_file_a_records
                        + result.summary.invalid_file_b_records
                    ),
                    completed_at=result.created_at,
                )
                session.add(job)
                session.commit()
        except Exception as exc:
            logger.warning("Failed to record ComparisonJob metadata in SQLite: %s", exc)

    def _validate_opaque_id(self, value: str, label: str) -> None:
        if not _OPAQUE_ID_RE.match(value):
            raise ValidationAppError(
                message=f"Invalid {label} format.",
                code="INVALID_IDENTIFIER",
            )

    def _load_workspace(self, workspace_id: str) -> tuple[Path, _WorkspaceMetadata]:
        self._validate_opaque_id(workspace_id, "workspace ID")
        ws_dir = self._settings.resolved_temp_dir / workspace_id
        meta_path = ws_dir / "workspace_meta.json"

        if not ws_dir.exists() or not meta_path.exists():
            raise WorkspaceExpiredError(
                "Comparison workspace was not found or has expired."
            )

        meta = _WorkspaceMetadata.model_validate_json(
            meta_path.read_text(encoding="utf-8")
        )
        if datetime.now(timezone.utc) > meta.expires_at:
            shutil.rmtree(ws_dir, ignore_errors=True)
            raise WorkspaceExpiredError()

        return ws_dir, meta

    def _find_workbook(
        self, workspace_id: str, workbook_id: str
    ) -> tuple[Path, _WorkspaceMetadata, _StoredWorkbookRecord]:
        self._validate_opaque_id(workbook_id, "workbook ID")
        ws_dir, meta = self._load_workspace(workspace_id)
        for record in meta.workbooks.values():
            if record is not None and record.summary.workbook_id == workbook_id:
                return ws_dir, meta, record
        raise NotFoundAppError(
            message="Workbook was not found in this workspace.",
            code="WORKBOOK_NOT_FOUND",
        )

    def _resolve_sheet_summary(
        self, workbook: StagedWorkbookSummary, requested_sheet: Optional[str]
    ) -> WorksheetSummary:
        if not workbook.sheets:
            raise ValidationAppError(
                message=f"Workbook '{workbook.original_filename}' has no worksheets.",
                code="WORKBOOK_EMPTY",
            )
        target_name = requested_sheet or workbook.sheets[0].name
        for sheet in workbook.sheets:
            if sheet.name == target_name:
                return sheet
        raise NotFoundAppError(
            message=f"Worksheet '{target_name}' was not found in '{workbook.original_filename}'.",
            code="WORKSHEET_NOT_FOUND",
        )

    def _touch_expiration(self, ws_dir: Path, meta: _WorkspaceMetadata) -> None:
        meta.expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=self._settings.temp_file_ttl_seconds
        )
        try:
            os.utime(ws_dir, None)
        except OSError:
            pass

    def _save_meta(self, ws_dir: Path, meta: _WorkspaceMetadata) -> None:
        meta_path = ws_dir / "workspace_meta.json"
        meta_path.write_text(
            json.dumps(meta.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )
