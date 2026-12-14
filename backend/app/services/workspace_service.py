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

from app.comparison.auto_matcher import resolve_auto_match_plan
from app.comparison.comparison_orchestrator import ComparisonOrchestrator
from app.core.config import Settings
from app.core.exceptions import (
    FileSecurityError,
    NotFoundAppError,
    ServiceUnavailableError,
    ValidationAppError,
    WorkspaceExpiredError,
)
from app.core.security import (
    build_upload_failure_diagnostics,
    cleanup_expired_temp_files,
    secure_temp_workspace,
)
from app.exporters.excel_exporter import (
    ExcelComparisonExporter,
    filter_comparison_records,
)
from app.exporters.pdf_exporter import PdfComparisonExporter
from app.models.comparison_job import ComparisonJob
from app.models.workspace_state import ComparisonArtifact, WorkspaceSession
from app.schemas.common import ErrorDetail
from app.schemas.comparison import (
    AutoCompareRequest,
    AutoCompareResponse,
    ColumnMutationResponse,
    ComparisonHistoryItem,
    ComparisonHistoryResponse,
    ComparisonRecord,
    ComparisonResult,
    ComparisonSummary,
    ComparisonSummaryResponse,
    ExportFilter,
    FieldComparisonRules,
    IdentifierMode,
    PaginatedComparisonResultsResponse,
    PrintReportDataResponse,
    RecordClassification,
    ResultMutationResponse,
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
from app.storage.blob_storage import (
    BlobStorageBackend,
    create_blob_storage_backend,
    validate_vercel_private_blob_url,
)

logger = logging.getLogger(__name__)

_OPAQUE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class _StoredWorkbookRecord(BaseModel):
    summary: StagedWorkbookSummary
    staged_filename: str
    storage_ref: Optional[str] = None
    storage_mode: Optional[str] = None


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
        blob_storage: Optional[BlobStorageBackend] = None,
    ) -> None:
        self._settings = settings
        self._file_service = file_service
        self._workbook_service = workbook_service
        self._orchestrator = comparison_orchestrator or ComparisonOrchestrator()
        self._session_factory = session_factory
        self._excel_exporter = excel_exporter or ExcelComparisonExporter()
        self._pdf_exporter = pdf_exporter or PdfComparisonExporter()
        self._blob_storage = blob_storage or create_blob_storage_backend(
            base_temp_dir=settings.resolved_temp_dir,
            blob_read_write_token=settings.blob_read_write_token,
            blob_store_id=settings.blob_store_id,
            vercel_oidc_token=settings.vercel_oidc_token,
            vercel_oidc_token_file=settings.vercel_oidc_token_file,
            is_production=settings.is_production,
            is_vercel=settings.is_vercel,
            allow_unconfigured_in_production=True,
        )

    def create_workspace(self) -> WorkspaceCreateResponse:
        """Provision a fresh isolated workspace backed by DB persistence + private storage."""
        if self._blob_storage.mode == "unconfigured":
            raise ServiceUnavailableError(
                message=(
                    self._settings.blob_configuration_error()
                    or "Private Vercel Blob storage is not configured."
                ),
                code="BLOB_STORAGE_UNCONFIGURED",
            )
        base_dir = self._settings.resolved_temp_dir
        base_dir.mkdir(parents=True, exist_ok=True)
        cleanup_expired_temp_files(base_dir, self._settings.temp_file_ttl_seconds)
        self._cleanup_expired_db_workspaces()

        workspace_id = f"ws_{uuid.uuid4().hex[:16]}"
        ws_dir = base_dir / workspace_id
        if self._blob_storage.mode == "local_temp":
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
        logger.info(
            "Created opaque workspace %s (ttl=%ds, storage=%s)",
            workspace_id,
            self._settings.temp_file_ttl_seconds,
            self._blob_storage.mode,
        )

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
        """Validate, stage privately, and inspect a workbook uploaded into file_a or file_b."""
        ws_dir, meta = self._load_workspace(workspace_id)
        payload = self._file_service.validate_upload(filename, content)

        workbook_id = f"wb_{uuid.uuid4().hex[:16]}"
        staged_filename = f"{workbook_id}{payload.file_extension}"
        object_pathname = f"{workspace_id}/{staged_filename}"

        try:
            with secure_temp_workspace(self._settings.resolved_temp_dir) as tmp_dir:
                inspect_path = tmp_dir / staged_filename
                inspect_path.write_bytes(payload.content)
                sheets = self._workbook_service.inspect_workbook(
                    inspect_path, payload.extension
                )
        except Exception as exc:
            diag = build_upload_failure_diagnostics(
                filename=payload.safe_filename,
                content=content,
                stage="workbook_inspection",
                exc=exc,
            )
            logger.warning("Workbook inspection failed diagnostics=%s", diag)
            raise

        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if payload.extension == ".xlsx"
            else "application/vnd.ms-excel"
        )
        stored_blob = self._blob_storage.put_bytes(
            pathname=object_pathname,
            content=payload.content,
            content_type=content_type,
        )

        # Remove previous staged workbook if replacing an existing slot
        previous = meta.workbooks.get(slot.value)
        if previous is not None:
            self._delete_workbook_blob(workspace_id, previous)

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
            storage_ref=stored_blob.storage_ref,
            storage_mode=stored_blob.mode,
        )
        # Invalidate prior configuration when a workbook changes
        meta.configuration = None
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return summary

    def upload_workbook_from_blob(
        self,
        workspace_id: str,
        slot: WorkbookSlot,
        blob_url: str,
        filename: str,
        expected_size: Optional[int] = None,
    ) -> StagedWorkbookSummary:
        """Fetch a client-uploaded private Vercel Blob, validate it, and stage cleanly."""
        self._load_workspace(workspace_id)
        validated_url = validate_vercel_private_blob_url(blob_url)
        if expected_size is not None and expected_size > self._settings.max_upload_size_bytes:
            self._blob_storage.delete(validated_url)
            raise FileSecurityError(
                f"Uploaded workbook exceeds maximum allowed size of {self._settings.max_upload_size_mb} MB.",
                code="FILE_TOO_LARGE",
            )

        content = self._blob_storage.get_bytes(validated_url)
        try:
            summary = self.upload_workbook(
                workspace_id=workspace_id,
                slot=slot,
                filename=filename,
                content=content,
            )
        finally:
            # Clean up temporary direct-upload staging blob so only the canonical workspace copy remains.
            self._blob_storage.delete(validated_url)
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
        ext = record.summary.detected_format or record.summary.extension
        summary, rows, total_records, filtered_records = self._with_materialized_workbook(
            workspace_id=workspace_id,
            record=record,
            processor=lambda staged_path: self._workbook_service.get_sheet_preview(
                file_path=staged_path,
                extension=ext,
                sheet_name=sheet_name,
                page=page,
                page_size=page_size,
                search=search,
            ),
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
        """Remove a staged workbook from the workspace and delete its private blob."""
        ws_dir, meta, record = self._find_workbook(workspace_id, workbook_id)
        slot = record.summary.slot
        self._delete_workbook_blob(workspace_id, record)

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

        fmt_a = rec_a.summary.detected_format or rec_a.summary.extension
        fmt_b = rec_b.summary.detected_format or rec_b.summary.extension

        _sum_a, rows_a = self._with_materialized_workbook(
            workspace_id=workspace_id,
            record=rec_a,
            processor=lambda p: self._workbook_service.read_sheet_rows(
                p, fmt_a, meta.configuration.file_a_sheet
            ),
        )
        _sum_b, rows_b = self._with_materialized_workbook(
            workspace_id=workspace_id,
            record=rec_b,
            processor=lambda p: self._workbook_service.read_sheet_rows(
                p, fmt_b, meta.configuration.file_b_sheet
            ),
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

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=[],
            deleted_columns=[],
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)
        self._persist_job_metadata(rec_a.summary, rec_b.summary, meta.configuration, result)

        return self._to_summary_response(result)

    def auto_compare(
        self, workspace_id: str, payload: AutoCompareRequest
    ) -> AutoCompareResponse:
        """Automatically pair columns, identify matching column, and compare File 1 vs File 2."""
        ws_dir, meta = self._load_workspace(workspace_id)
        rec_a = meta.workbooks.get(WorkbookSlot.FILE_A.value)
        rec_b = meta.workbooks.get(WorkbookSlot.FILE_B.value)

        if rec_a is None or rec_b is None:
            raise ValidationAppError(
                message="Please upload both Excel File 1 and Excel File 2 before comparing.",
                code="MISSING_WORKBOOKS",
            )

        sheet_a_summary = self._resolve_preferred_sheet(
            rec_a.summary, payload.file_a_sheet
        )
        sheet_b_summary = self._resolve_preferred_sheet(
            rec_b.summary, payload.file_b_sheet
        )

        if sheet_a_summary.is_empty or sheet_b_summary.is_empty:
            raise ValidationAppError(
                message="One of the selected worksheets has no populated rows to compare.",
                code="WORKBOOK_EMPTY",
            )

        fmt_a = rec_a.summary.detected_format or rec_a.summary.extension
        fmt_b = rec_b.summary.detected_format or rec_b.summary.extension

        _, rows_a = self._with_materialized_workbook(
            workspace_id=workspace_id,
            record=rec_a,
            processor=lambda p: self._workbook_service.read_sheet_rows(
                p, fmt_a, sheet_a_summary.name
            ),
        )
        _, rows_b = self._with_materialized_workbook(
            workspace_id=workspace_id,
            record=rec_b,
            processor=lambda p: self._workbook_service.read_sheet_rows(
                p, fmt_b, sheet_b_summary.name
            ),
        )

        plan = resolve_auto_match_plan(
            workbook_service=self._workbook_service,
            workspace_id=workspace_id,
            sheet_a=sheet_a_summary,
            sheet_b=sheet_b_summary,
            rows_a=rows_a,
            rows_b=rows_b,
            requested_identifier_column=payload.identifier_column,
        )

        if not plan.confident or not plan.configuration_identifier:
            self._touch_expiration(ws_dir, meta)
            self._save_meta(ws_dir, meta)
            return AutoCompareResponse(
                status="needs_identifier_selection",
                comparison=None,
                identifier_column=None,
                message=plan.reason,
                candidates=plan.candidates,
            )

        config = WorkspaceConfigurationRequest(
            file_a_sheet=sheet_a_summary.name,
            file_b_sheet=sheet_b_summary.name,
            identifier_mode=IdentifierMode.SINGLE,
            identifier_columns=[plan.configuration_identifier],
            column_mappings=plan.column_mappings,
            compared_fields=[
                m.source_column for m in plan.column_mappings if m.compare_values
            ],
            require_field_comparison=False,
            case_sensitive_ids=False,
            trim_whitespace=True,
        )
        meta.configuration = config

        rules = FieldComparisonRules(
            trim_field_whitespace=True,
            case_sensitive_values=True,
            normalize_numeric_values=False,
            normalize_dates=True,
            treat_blank_and_null_equal=True,
        )
        result = self._orchestrator.run(
            workspace_id=workspace_id,
            configuration=config,
            rows_a=rows_a,
            rows_b=rows_b,
            field_rules=rules,
            baseline_filename=rec_a.summary.original_filename,
            target_filename=rec_b.summary.original_filename,
        )

        raw_headers = [c.key for c in sheet_a_summary.headers]
        ordered_cols = [
            plan.configuration_identifier,
            *[h for h in raw_headers if h != plan.configuration_identifier],
        ]
        result.configuration["column_order"] = ordered_cols
        result.configuration["deleted_columns"] = []

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=[],
            deleted_columns=[],
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)
        self._persist_job_metadata(rec_a.summary, rec_b.summary, config, result)

        return AutoCompareResponse(
            status="completed",
            comparison=self._to_summary_response(result),
            identifier_column=plan.configuration_identifier,
            message=plan.reason,
            candidates=plan.candidates,
        )

    def delete_comparison_result(
        self, workspace_id: str, comparison_id: str, result_id: str
    ) -> ResultMutationResponse:
        """Delete a single result row from saved comparison results & exports without altering source files."""
        self._validate_opaque_id(result_id, "result ID")
        ws_dir, meta = self._load_workspace(workspace_id)
        result, deleted_entries, del_col_entries = self._load_comparison_state(
            workspace_id, comparison_id
        )

        target_idx: Optional[int] = None
        target_rec: Optional[ComparisonRecord] = None
        for idx, rec in enumerate(result.results):
            if rec.result_id == result_id:
                target_idx = idx
                target_rec = rec
                break

        if target_idx is None or target_rec is None:
            raise NotFoundAppError(
                message="Comparison record was not found.",
                code="RESULT_NOT_FOUND",
            )

        result.results.pop(target_idx)
        result.summary = self._recompute_summary(result)

        deleted_entries = [e for e in deleted_entries if e.get("result_id") != result_id]
        deleted_entries.append(
            {
                "result_id": result_id,
                "index": target_idx,
                "record": target_rec.model_dump(mode="json"),
            }
        )

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=deleted_entries,
            deleted_columns=del_col_entries,
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)
        self._sync_job_missing_count(comparison_id, result.summary.missing_records)

        return ResultMutationResponse(
            status="deleted",
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            result_id=result_id,
            record=target_rec,
            summary=result.summary,
        )

    def restore_comparison_result(
        self, workspace_id: str, comparison_id: str, result_id: str
    ) -> ResultMutationResponse:
        """Undo row deletion by restoring the removed ComparisonRecord into persisted results."""
        self._validate_opaque_id(result_id, "result ID")
        ws_dir, meta = self._load_workspace(workspace_id)
        result, deleted_entries, del_col_entries = self._load_comparison_state(
            workspace_id, comparison_id
        )

        matched_entry = next(
            (e for e in deleted_entries if e.get("result_id") == result_id),
            None,
        )
        if matched_entry is None:
            raise NotFoundAppError(
                message="Deleted record could not be located for undo.",
                code="RESULT_NOT_FOUND",
            )

        restored_rec = ComparisonRecord.model_validate(matched_entry["record"])
        deleted_cols = {
            str(c) for c in (result.configuration.get("deleted_columns") or [])
        }
        if deleted_cols and restored_rec.file_a_original is not None:
            restored_rec.file_a_original = {
                k: v
                for k, v in restored_rec.file_a_original.items()
                if k not in deleted_cols
            }
        if all(r.result_id != result_id for r in result.results):
            insert_idx = max(0, min(int(matched_entry.get("index", len(result.results))), len(result.results)))
            result.results.insert(insert_idx, restored_rec)

        result.summary = self._recompute_summary(result)

        remaining_entries = [e for e in deleted_entries if e.get("result_id") != result_id]

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=remaining_entries,
            deleted_columns=del_col_entries,
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)
        self._sync_job_missing_count(comparison_id, result.summary.missing_records)

        return ResultMutationResponse(
            status="restored",
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            result_id=result_id,
            record=restored_rec,
            summary=result.summary,
        )

    _PROTECTED_SYSTEM_COLUMNS = frozenset(
        {
            "sl no",
            "sl_no",
            "slno",
            "file a row no",
            "file_a_row_no",
            "file a row",
            "file_a_row",
        }
    )

    def _is_protected_column(self, column_name: str) -> bool:
        normalized = re.sub(r"[\s_]+", " ", column_name.strip().lower()).rstrip(".")
        compact = normalized.replace(" ", "_")
        return (
            normalized in self._PROTECTED_SYSTEM_COLUMNS
            or compact in self._PROTECTED_SYSTEM_COLUMNS
        )

    def _current_visible_columns(self, result: ComparisonResult) -> List[str]:
        deleted_set = {str(c) for c in (result.configuration.get("deleted_columns") or [])}
        configured = [
            str(c)
            for c in (result.configuration.get("column_order") or [])
            if str(c) not in deleted_set
        ]
        seen: set[str] = set()
        raw_cols: List[str] = []
        for rec in result.results:
            if not rec.file_a_original:
                continue
            for key in rec.file_a_original.keys():
                if key not in seen and key not in deleted_set:
                    seen.add(key)
                    raw_cols.append(key)
        if configured:
            in_records = [c for c in configured if c in seen]
            extras = [c for c in raw_cols if c not in set(in_records)]
            return [*in_records, *extras]
        id_cols = [
            str(c)
            for c in (result.configuration.get("identifier_columns") or [])
            if str(c) in seen and str(c) not in deleted_set
        ]
        remaining = [c for c in raw_cols if c not in set(id_cols)]
        return [*id_cols, *remaining]

    def delete_comparison_column(
        self, workspace_id: str, comparison_id: str, column_name: str
    ) -> ColumnMutationResponse:
        """Delete an entire column header and all its values from comparison results & exports."""
        col_key = column_name.strip()
        if not col_key:
            raise ValidationAppError(
                message="Column name must not be empty.",
                code="INVALID_COLUMN_NAME",
            )
        if self._is_protected_column(col_key):
            raise ValidationAppError(
                message=f"System column '{col_key}' is protected and cannot be deleted.",
                code="PROTECTED_COLUMN",
            )

        ws_dir, meta = self._load_workspace(workspace_id)
        result, deleted_rows, del_col_entries = self._load_comparison_state(
            workspace_id, comparison_id
        )

        visible_cols = self._current_visible_columns(result)
        if col_key not in visible_cols:
            raise NotFoundAppError(
                message=f"Column '{col_key}' was not found in comparison results.",
                code="COLUMN_NOT_FOUND",
            )

        if not result.configuration.get("column_order"):
            result.configuration["column_order"] = list(visible_cols)

        values_by_id: Dict[str, str] = {}
        affected = 0
        for rec in result.results:
            if rec.file_a_original and col_key in rec.file_a_original:
                values_by_id[rec.result_id] = rec.file_a_original.pop(col_key)
                affected += 1

        # Also strip from buffered deleted rows so future row/column undos remain consistent
        for entry in deleted_rows:
            row_orig = (entry.get("record") or {}).get("file_a_original")
            if isinstance(row_orig, dict) and col_key in row_orig:
                rid = entry.get("result_id")
                if isinstance(rid, str):
                    values_by_id[rid] = row_orig.pop(col_key)

        deleted_cols_list = [
            str(c) for c in (result.configuration.get("deleted_columns") or [])
        ]
        if col_key not in deleted_cols_list:
            deleted_cols_list.append(col_key)
        result.configuration["deleted_columns"] = deleted_cols_list

        del_col_entries = [
            e for e in del_col_entries if e.get("column_name") != col_key
        ]
        del_col_entries.append(
            {
                "column_name": col_key,
                "original_order": list(result.configuration["column_order"]),
                "values_by_result_id": values_by_id,
            }
        )

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=deleted_rows,
            deleted_columns=del_col_entries,
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return ColumnMutationResponse(
            status="deleted",
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            column_name=col_key,
            affected_records=affected,
            columns=self._current_visible_columns(result),
        )

    def restore_comparison_column(
        self, workspace_id: str, comparison_id: str, column_name: str
    ) -> ColumnMutationResponse:
        """Undo column deletion by restoring its header, all values, and exact original column position."""
        col_key = column_name.strip()
        ws_dir, meta = self._load_workspace(workspace_id)
        result, deleted_rows, del_col_entries = self._load_comparison_state(
            workspace_id, comparison_id
        )

        matched = next(
            (e for e in del_col_entries if e.get("column_name") == col_key),
            None,
        )
        if matched is None:
            raise NotFoundAppError(
                message=f"Deleted column '{col_key}' could not be located for undo.",
                code="COLUMN_NOT_FOUND",
            )

        values_by_id: Dict[str, str] = matched.get("values_by_result_id", {})
        original_order: List[str] = list(
            result.configuration.get("column_order")
            or matched.get("original_order")
            or []
        )
        deleted_cols_list = [
            str(c)
            for c in (result.configuration.get("deleted_columns") or [])
            if str(c) != col_key
        ]
        result.configuration["deleted_columns"] = deleted_cols_list
        still_deleted = set(deleted_cols_list)

        affected = 0
        for rec in result.results:
            if rec.file_a_original is None:
                continue
            if rec.result_id in values_by_id:
                rec.file_a_original[col_key] = values_by_id[rec.result_id]
                affected += 1
            if original_order:
                reordered: Dict[str, str] = {}
                for k in original_order:
                    if k not in still_deleted and k in rec.file_a_original:
                        reordered[k] = rec.file_a_original[k]
                for k, v in rec.file_a_original.items():
                    if k not in reordered and k not in still_deleted:
                        reordered[k] = v
                rec.file_a_original = reordered

        for entry in deleted_rows:
            rid = entry.get("result_id")
            row_orig = (entry.get("record") or {}).get("file_a_original")
            if isinstance(row_orig, dict) and isinstance(rid, str) and rid in values_by_id:
                row_orig[col_key] = values_by_id[rid]

        remaining_entries = [
            e for e in del_col_entries if e.get("column_name") != col_key
        ]

        self._save_comparison_state(
            workspace_id=workspace_id,
            result=result,
            deleted_rows=deleted_rows,
            deleted_columns=remaining_entries,
        )
        self._touch_expiration(ws_dir, meta)
        self._save_meta(ws_dir, meta)

        return ColumnMutationResponse(
            status="restored",
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            column_name=col_key,
            affected_records=affected,
            columns=self._current_visible_columns(result),
        )

    def _recompute_summary(self, result: ComparisonResult) -> ComparisonSummary:
        matched = 0
        changed = 0
        missing = 0
        new = 0
        dup_rows = 0
        invalid_a = 0
        invalid_b = 0

        for rec in result.results:
            if rec.classification == RecordClassification.MATCHED:
                matched += 1
            elif rec.classification == RecordClassification.CHANGED:
                changed += 1
            elif rec.classification == RecordClassification.MISSING:
                missing += 1
            elif rec.classification == RecordClassification.NEW:
                new += 1
            elif rec.classification == RecordClassification.INVALID:
                if rec.file_a_row is not None:
                    invalid_a += 1
                if rec.file_b_row is not None:
                    invalid_b += 1

            if rec.duplicate_flags.is_duplicate:
                dup_rows += 1

        return ComparisonSummary(
            total_file_a_records=result.summary.total_file_a_records,
            total_file_b_records=result.summary.total_file_b_records,
            matched_records=matched,
            changed_records=changed,
            missing_records=missing,
            new_records=new,
            duplicate_groups=result.summary.duplicate_groups,
            duplicate_rows=dup_rows,
            invalid_file_a_records=invalid_a,
            invalid_file_b_records=invalid_b,
        )

    def get_comparison_summary(
        self, workspace_id: str, comparison_id: str
    ) -> ComparisonSummaryResponse:
        """Return summary, configuration, diagnostics, and duplicate groups."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        return self._to_summary_response(result)

    def _query_missing_records(
        self,
        result: ComparisonResult,
        *,
        search: str = "",
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
    ) -> List[ComparisonRecord]:
        """Filter strictly to Missing records in File A, apply search/sort, and compute sequential sl_no."""
        records = [
            r
            for r in result.results
            if r.classification == RecordClassification.MISSING
        ]
        search_term = search.strip().lower()
        if search_term:
            records = [
                r for r in records if self._record_matches_search(r, search_term)
            ]

        records = self._sort_records(records, sort_by=sort_by, sort_dir=sort_dir)
        return [
            rec.model_copy(update={"sl_no": idx + 1})
            for idx, rec in enumerate(records)
        ]

    def _sort_records(
        self,
        records: List[ComparisonRecord],
        *,
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
    ) -> List[ComparisonRecord]:
        if not sort_by:
            return list(records)
        reverse = sort_dir.strip().lower() == "desc"
        key_name = sort_by.strip()

        def sort_key(rec: ComparisonRecord):
            if key_name == "file_a_row":
                return (rec.file_a_row is None, rec.file_a_row or 0)
            if key_name == "key":
                return rec.original_key_display.strip().lower()
            val = (rec.file_a_original or {}).get(key_name, "")
            return str(val).strip().lower()

        return sorted(records, key=sort_key, reverse=reverse)

    def get_comparison_results(
        self,
        workspace_id: str,
        comparison_id: str,
        *,
        classification: Optional[str] = None,
        duplicate_only: bool = False,
        search: str = "",
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedComparisonResultsResponse:
        """Return paginated, filterable, sortable ComparisonRecord items with sequential sl_no."""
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

        records = self._sort_records(records, sort_by=sort_by, sort_dir=sort_dir)

        filtered_items = len(records)
        total_pages = max(1, (filtered_items + page_size - 1) // page_size)
        safe_page = min(page, total_pages)
        start = (safe_page - 1) * page_size
        end = start + page_size

        numbered_page = [
            rec.model_copy(update={"sl_no": start + idx + 1})
            for idx, rec in enumerate(records[start:end])
        ]

        return PaginatedComparisonResultsResponse(
            comparison_id=comparison_id,
            workspace_id=workspace_id,
            page=safe_page,
            page_size=page_size,
            total_items=total_items,
            filtered_items=filtered_items,
            total_pages=total_pages,
            items=numbered_page,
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
        result, _deleted_rows, _deleted_cols = self._load_comparison_state(
            workspace_id, comparison_id
        )
        return result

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
        export_filter: ExportFilter = ExportFilter.MISSING,
        search: str = "",
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
    ) -> tuple[bytes, str]:
        """Render Missing Records Excel workbook with sequential SL No. and original File A Row No."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        missing_records = self._query_missing_records(
            result, search=search, sort_by=sort_by, sort_dir=sort_dir
        )
        payload = self._excel_exporter.export_bytes(
            result, ExportFilter.MISSING, records_override=missing_records
        )
        filename = f"excelcompare_missing_{comparison_id}.xlsx"
        self._archive_private_export(
            workspace_id=workspace_id,
            filename=filename,
            payload=payload,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        return payload, filename

    def export_comparison_pdf(
        self,
        workspace_id: str,
        comparison_id: str,
        export_filter: ExportFilter = ExportFilter.MISSING,
        search: str = "",
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
    ) -> tuple[bytes, str]:
        """Render Missing Records PDF report with sequential SL No. and original File A Row No."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        missing_records = self._query_missing_records(
            result, search=search, sort_by=sort_by, sort_dir=sort_dir
        )
        payload = self._pdf_exporter.export_bytes(
            result, ExportFilter.MISSING, records_override=missing_records
        )
        filename = f"excelcompare_missing_{comparison_id}.pdf"
        self._archive_private_export(
            workspace_id=workspace_id,
            filename=filename,
            payload=payload,
            content_type="application/pdf",
        )
        return payload, filename

    def get_print_report_data(
        self,
        workspace_id: str,
        comparison_id: str,
        export_filter: ExportFilter = ExportFilter.MISSING,
        max_records: int = 5000,
        search: str = "",
        sort_by: Optional[str] = None,
        sort_dir: str = "asc",
    ) -> PrintReportDataResponse:
        """Return Missing-only print payload with sequential SL No. and original File A Row No."""
        result = self._load_comparison_result(workspace_id, comparison_id)
        filtered = self._query_missing_records(
            result, search=search, sort_by=sort_by, sort_dir=sort_dir
        )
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
            stored_cfg = {**result.configuration, "workspace_id": result.workspace_id}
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
                    config_json=json.dumps(stored_cfg),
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

    def _sync_job_missing_count(self, comparison_id: str, missing_count: int) -> None:
        if self._session_factory is None:
            return
        try:
            with self._session_factory() as session:
                job = session.get(ComparisonJob, comparison_id)
                if job is not None:
                    job.missing_count = missing_count
                    session.commit()
        except Exception as exc:
            logger.warning("Failed to update ComparisonJob missing_count: %s", exc)

    def get_comparison_history(self, limit: int = 50) -> ComparisonHistoryResponse:
        """Return chronological list of saved File A vs File B comparisons from the database."""
        if self._session_factory is None:
            raise ServiceUnavailableError(
                message=(
                    self._settings.database_configuration_error
                    or "Comparison history database is unavailable."
                ),
                code="DATABASE_UNAVAILABLE",
            )
        with self._session_factory() as session:
            jobs = (
                session.query(ComparisonJob)
                .order_by(ComparisonJob.created_at.desc())
                .limit(limit)
                .all()
            )
            items: List[ComparisonHistoryItem] = []
            for job in jobs:
                ws_id: Optional[str] = None
                try:
                    cfg_obj = json.loads(job.config_json or "{}")
                    if isinstance(cfg_obj, dict):
                        raw_ws = cfg_obj.get("workspace_id")
                        if isinstance(raw_ws, str):
                            ws_id = raw_ws
                except Exception:
                    pass
                items.append(
                    ComparisonHistoryItem(
                        comparison_id=job.id,
                        workspace_id=ws_id,
                        compared_at=job.completed_at or job.created_at,
                        file_a_filename=job.baseline_filename,
                        file_b_filename=job.target_filename,
                        total_file_a_records=job.total_baseline_records,
                        total_file_b_records=job.total_target_records,
                        found_in_both_count=job.matched_count + job.changed_count,
                        missing_records_count=job.missing_count,
                    )
                )
            return ComparisonHistoryResponse(items=items)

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
        now = datetime.now(timezone.utc)

        meta_from_db: Optional[_WorkspaceMetadata] = None
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(WorkspaceSession, workspace_id)
                if row is not None:
                    meta_from_db = _WorkspaceMetadata.model_validate_json(row.meta_json)

        meta_from_disk: Optional[_WorkspaceMetadata] = None
        if meta_path.exists():
            meta_from_disk = _WorkspaceMetadata.model_validate_json(
                meta_path.read_text(encoding="utf-8")
            )

        meta = meta_from_db or meta_from_disk
        if meta is None:
            raise WorkspaceExpiredError(
                "Comparison workspace was not found or has expired."
            )

        # Honor explicit expiration on either database record or local workspace metadata file.
        effective_expiry = _ensure_utc(meta.expires_at)
        if meta_from_disk is not None:
            disk_expiry = _ensure_utc(meta_from_disk.expires_at)
            if disk_expiry < effective_expiry:
                effective_expiry = disk_expiry

        if now > effective_expiry:
            self._purge_workspace_resources(workspace_id, meta, ws_dir)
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

    def _resolve_preferred_sheet(
        self, workbook: StagedWorkbookSummary, requested_sheet: Optional[str]
    ) -> WorksheetSummary:
        if requested_sheet:
            return self._resolve_sheet_summary(workbook, requested_sheet)
        for sheet in workbook.sheets:
            if not sheet.is_empty:
                return sheet
        return self._resolve_sheet_summary(workbook, None)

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
            if ws_dir.exists():
                os.utime(ws_dir, None)
        except OSError:
            pass

    def _save_meta(self, ws_dir: Path, meta: _WorkspaceMetadata) -> None:
        payload_json = json.dumps(meta.model_dump(mode="json"), indent=2)
        if self._session_factory is not None:
            with self._session_factory() as session:
                row = session.get(WorkspaceSession, meta.workspace_id)
                if row is None:
                    session.add(
                        WorkspaceSession(
                            workspace_id=meta.workspace_id,
                            created_at=_ensure_utc(meta.created_at),
                            expires_at=_ensure_utc(meta.expires_at),
                            meta_json=payload_json,
                        )
                    )
                else:
                    row.expires_at = _ensure_utc(meta.expires_at)
                    row.meta_json = payload_json
                session.commit()

        if self._blob_storage.mode == "local_temp":
            ws_dir.mkdir(parents=True, exist_ok=True)
            meta_path = ws_dir / "workspace_meta.json"
            meta_path.write_text(payload_json, encoding="utf-8")

    def _save_comparison_state(
        self,
        workspace_id: str,
        result: ComparisonResult,
        deleted_rows: List[dict],
        deleted_columns: List[dict],
    ) -> None:
        result_json = json.dumps(result.model_dump(mode="json"))
        deleted_rows_json = json.dumps(deleted_rows)
        deleted_cols_json = json.dumps(deleted_columns)
        now = datetime.now(timezone.utc)

        if self._session_factory is not None:
            with self._session_factory() as session:
                artifact = session.get(ComparisonArtifact, result.comparison_id)
                if artifact is None:
                    session.add(
                        ComparisonArtifact(
                            comparison_id=result.comparison_id,
                            workspace_id=workspace_id,
                            result_json=result_json,
                            deleted_rows_json=deleted_rows_json,
                            deleted_columns_json=deleted_cols_json,
                            created_at=_ensure_utc(result.created_at),
                            updated_at=now,
                        )
                    )
                else:
                    artifact.result_json = result_json
                    artifact.deleted_rows_json = deleted_rows_json
                    artifact.deleted_columns_json = deleted_cols_json
                    artifact.updated_at = now
                session.commit()
            return

        ws_dir = self._settings.resolved_temp_dir / workspace_id
        ws_dir.mkdir(parents=True, exist_ok=True)
        (ws_dir / f"{result.comparison_id}.json").write_text(result_json, encoding="utf-8")
        (ws_dir / f"{result.comparison_id}_deleted.json").write_text(
            deleted_rows_json, encoding="utf-8"
        )
        (ws_dir / f"{result.comparison_id}_deleted_columns.json").write_text(
            deleted_cols_json, encoding="utf-8"
        )

    def _load_comparison_state(
        self, workspace_id: str, comparison_id: str
    ) -> tuple[ComparisonResult, List[dict], List[dict]]:
        self._validate_opaque_id(comparison_id, "comparison ID")
        ws_dir, _meta = self._load_workspace(workspace_id)

        if self._session_factory is not None:
            with self._session_factory() as session:
                artifact = session.get(ComparisonArtifact, comparison_id)
                if artifact is not None and artifact.workspace_id == workspace_id:
                    return (
                        ComparisonResult.model_validate_json(artifact.result_json),
                        json.loads(artifact.deleted_rows_json or "[]"),
                        json.loads(artifact.deleted_columns_json or "[]"),
                    )

        result_path = ws_dir / f"{comparison_id}.json"
        if not result_path.exists():
            raise NotFoundAppError(
                message="Comparison result was not found in this workspace.",
                code="COMPARISON_NOT_FOUND",
            )
        deleted_rows_path = ws_dir / f"{comparison_id}_deleted.json"
        deleted_cols_path = ws_dir / f"{comparison_id}_deleted_columns.json"
        return (
            ComparisonResult.model_validate_json(result_path.read_text(encoding="utf-8")),
            (
                json.loads(deleted_rows_path.read_text(encoding="utf-8"))
                if deleted_rows_path.exists()
                else []
            ),
            (
                json.loads(deleted_cols_path.read_text(encoding="utf-8"))
                if deleted_cols_path.exists()
                else []
            ),
        )

    def _with_materialized_workbook(
        self,
        workspace_id: str,
        record: _StoredWorkbookRecord,
        processor,
    ):
        storage_ref = record.storage_ref or f"{workspace_id}/{record.staged_filename}"
        content = self._blob_storage.get_bytes(storage_ref)
        with secure_temp_workspace(self._settings.resolved_temp_dir) as tmp_dir:
            staged_path = tmp_dir / record.staged_filename
            staged_path.write_bytes(content)
            return processor(staged_path)

    def _delete_workbook_blob(
        self, workspace_id: str, record: _StoredWorkbookRecord
    ) -> None:
        storage_ref = record.storage_ref or f"{workspace_id}/{record.staged_filename}"
        self._blob_storage.delete(storage_ref)

    def _archive_private_export(
        self,
        workspace_id: str,
        filename: str,
        payload: bytes,
        content_type: str,
    ) -> None:
        if self._blob_storage.mode != "vercel_blob":
            return
        try:
            self._blob_storage.put_bytes(
                pathname=f"exports/{workspace_id}/{filename}",
                content=payload,
                content_type=content_type,
            )
        except Exception as exc:
            logger.warning("Private export archival warning: %s", exc)

    def _cleanup_expired_db_workspaces(self) -> None:
        if self._session_factory is None:
            return
        now = datetime.now(timezone.utc)
        try:
            with self._session_factory() as session:
                expired = (
                    session.query(WorkspaceSession)
                    .filter(WorkspaceSession.expires_at < now)
                    .limit(20)
                    .all()
                )
                for row in expired:
                    try:
                        meta = _WorkspaceMetadata.model_validate_json(row.meta_json)
                    except Exception:
                        meta = None
                    ws_dir = self._settings.resolved_temp_dir / row.workspace_id
                    if meta is not None:
                        for record in meta.workbooks.values():
                            if record is not None:
                                self._delete_workbook_blob(row.workspace_id, record)
                    session.query(ComparisonArtifact).filter(
                        ComparisonArtifact.workspace_id == row.workspace_id
                    ).delete()
                    session.delete(row)
                    shutil.rmtree(ws_dir, ignore_errors=True)
                if expired:
                    session.commit()
        except Exception as exc:
            logger.debug("Ignoring expired DB workspace cleanup warning: %s", exc)

    def _purge_workspace_resources(
        self, workspace_id: str, meta: _WorkspaceMetadata, ws_dir: Path
    ) -> None:
        for record in meta.workbooks.values():
            if record is not None:
                self._delete_workbook_blob(workspace_id, record)
        if self._session_factory is not None:
            try:
                with self._session_factory() as session:
                    session.query(ComparisonArtifact).filter(
                        ComparisonArtifact.workspace_id == workspace_id
                    ).delete()
                    row = session.get(WorkspaceSession, workspace_id)
                    if row is not None:
                        session.delete(row)
                    session.commit()
            except Exception as exc:
                logger.warning("Failed to purge expired workspace %s from DB: %s", workspace_id, exc)
        shutil.rmtree(ws_dir, ignore_errors=True)
