"""Comparison configuration, execution, audit trail, and result schemas."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class IdentifierMode(str, Enum):
    """Record identification strategy across compared workbooks."""

    SINGLE = "single"
    COMPOSITE = "composite"


class RecordClassification(str, Enum):
    """Primary mutually-exclusive record classification outcomes."""

    MATCHED = "MATCHED"
    CHANGED = "CHANGED"
    MISSING = "MISSING"
    NEW = "NEW"
    INVALID = "INVALID"


class MatchingRelationship(str, Enum):
    """Cardinality relationship for paired or unmatched record occurrences."""

    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_ONE = "many_to_one"
    MANY_TO_MANY = "many_to_many"
    UNMATCHED_BASELINE = "unmatched_baseline"
    UNMATCHED_TARGET = "unmatched_target"
    INVALID_KEY = "invalid_key"


class ColumnMapping(BaseModel):
    """Maps a source column header in Workbook A to its counterpart in Workbook B."""

    source_column: str = Field(..., min_length=1, description="Column header in baseline workbook.")
    target_column: str = Field(..., min_length=1, description="Column header in target workbook.")
    is_identifier: bool = Field(
        default=False,
        description="Whether this mapped pair participates in record identification.",
    )
    compare_values: bool = Field(
        default=True,
        description="Whether field value changes should be tracked for matching records.",
    )


class ComparisonConfigSchema(BaseModel):
    """Configuration contract for workbook comparison execution."""

    identifier_mode: IdentifierMode = Field(
        default=IdentifierMode.SINGLE,
        description="Single-column or multi-column composite record matching.",
    )
    identifier_columns: List[str] = Field(
        ...,
        min_length=1,
        description="Normalized column names used to uniquely identify records.",
    )
    column_mappings: List[ColumnMapping] = Field(
        default_factory=list,
        description="Explicit mappings between differently named headers.",
    )
    compared_fields: List[str] = Field(
        default_factory=list,
        description="Selected fields to compare for previous vs current changes.",
    )
    case_sensitive_ids: bool = Field(default=False)
    trim_whitespace: bool = Field(default=True)

    @model_validator(mode="after")
    def validate_identifier_count(self) -> "ComparisonConfigSchema":
        if self.identifier_mode == IdentifierMode.SINGLE and len(self.identifier_columns) != 1:
            raise ValueError(
                "Single identifier mode requires exactly one identifier column."
            )
        if self.identifier_mode == IdentifierMode.COMPOSITE and len(self.identifier_columns) < 2:
            raise ValueError(
                "Composite identifier mode requires at least two identifier columns."
            )
        return self


class WorkbookMetadataSchema(BaseModel):
    """Sanitized workbook intake metadata (no raw document public exposure)."""

    original_filename: str
    extension: str
    size_bytes: int = Field(..., ge=1)
    sha256_digest: str
    sheet_names: List[str] = Field(default_factory=list)
    selected_sheet: Optional[str] = None


class FieldComparisonRules(BaseModel):
    """Configurable rules governing field-level value equality and diffing."""

    trim_field_whitespace: bool = Field(default=True)
    case_sensitive_values: bool = Field(default=True)
    normalize_numeric_values: bool = Field(default=False)
    normalize_dates: bool = Field(default=True)
    treat_blank_and_null_equal: bool = Field(default=True)


class CompareExecutionRequest(BaseModel):
    """Request payload for POST /api/workspaces/{workspace_id}/compare."""

    field_rules: FieldComparisonRules = Field(default_factory=FieldComparisonRules)


class DuplicateFlags(BaseModel):
    """Orthogonal duplicate diagnostics attached to a ComparisonRecord."""

    is_duplicate: bool = False
    is_duplicate_in_file_a: bool = False
    is_duplicate_in_file_b: bool = False
    duplicate_group_id: Optional[str] = None
    file_a_occurrence_count: int = Field(default=0, ge=0)
    file_b_occurrence_count: int = Field(default=0, ge=0)


class DuplicateGroupInfo(BaseModel):
    """Summary of all repeated occurrences for a duplicated identification key."""

    duplicate_group_id: str
    normalized_key: str
    original_key_display: str
    file_a_count: int = Field(..., ge=0)
    file_b_count: int = Field(..., ge=0)
    file_a_rows: List[int] = Field(default_factory=list)
    file_b_rows: List[int] = Field(default_factory=list)
    matched_pairs_count: int = Field(default=0, ge=0)
    unmatched_file_a_count: int = Field(default=0, ge=0)
    unmatched_file_b_count: int = Field(default=0, ge=0)
    summary: str


class FieldDifference(BaseModel):
    """Field-level previous vs current diff with source Excel rows and rules."""

    field_name: str
    target_field_name: str
    previous_value: str
    current_value: str
    file_a_row: int = Field(..., ge=1)
    file_b_row: int = Field(..., ge=1)
    applied_rules: List[str] = Field(default_factory=list)


class ComparisonRecord(BaseModel):
    """Single audited comparison record preserving original workbook row data."""

    sl_no: Optional[int] = Field(default=None, ge=1)
    result_id: str
    classification: RecordClassification
    duplicate_flags: DuplicateFlags = Field(default_factory=DuplicateFlags)
    file_a_sheet: Optional[str] = None
    file_b_sheet: Optional[str] = None
    file_a_row: Optional[int] = Field(default=None, ge=1)
    file_b_row: Optional[int] = Field(default=None, ge=1)
    file_a_original: Optional[Dict[str, str]] = None
    file_b_original: Optional[Dict[str, str]] = None
    original_key: Dict[str, str] = Field(default_factory=dict)
    original_key_display: str = ""
    normalized_key: Optional[str] = None
    matching_relationship: MatchingRelationship
    field_differences: List[FieldDifference] = Field(default_factory=list)
    reason: str


class ComparisonSummary(BaseModel):
    """Mutually exclusive classification counts plus orthogonal duplicate counts."""

    total_file_a_records: int = Field(..., ge=0)
    total_file_b_records: int = Field(..., ge=0)
    matched_records: int = Field(..., ge=0)
    changed_records: int = Field(..., ge=0)
    missing_records: int = Field(..., ge=0)
    new_records: int = Field(..., ge=0)
    duplicate_groups: int = Field(..., ge=0)
    duplicate_rows: int = Field(..., ge=0)
    invalid_file_a_records: int = Field(..., ge=0)
    invalid_file_b_records: int = Field(..., ge=0)


class ComparisonDiagnostics(BaseModel):
    """Performance telemetry and algorithm provenance for a comparison run."""

    execution_time_ms: float = Field(..., ge=0.0)
    records_per_second: float = Field(..., ge=0.0)
    normalization_rules_applied: List[str] = Field(default_factory=list)
    pairing_strategy: str
    duplicate_pairing_fallback_groups: int = Field(default=0, ge=0)
    warnings: List[str] = Field(default_factory=list)


class ComparisonSummaryResponse(BaseModel):
    """Metadata, summary counts, and duplicate groups for a comparison execution."""

    comparison_id: str
    workspace_id: str
    status: str = Field(default="completed")
    baseline_filename: str = Field(default="")
    target_filename: str = Field(default="")
    disabled_comparison_fields: List[str] = Field(default_factory=list)
    summary: ComparisonSummary
    configuration: Dict[str, object]
    field_rules: FieldComparisonRules
    diagnostics: ComparisonDiagnostics
    duplicate_groups: List[DuplicateGroupInfo] = Field(default_factory=list)
    created_at: datetime
    algorithm_version: str


class PaginatedComparisonResultsResponse(BaseModel):
    """Paginated, filterable comparison result records."""

    comparison_id: str
    workspace_id: str
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    total_items: int = Field(..., ge=0)
    filtered_items: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=1)
    items: List[ComparisonRecord] = Field(default_factory=list)


class ComparisonResult(ComparisonSummaryResponse):
    """Complete comparison output structure including all ComparisonRecord entries."""

    results: List[ComparisonRecord] = Field(default_factory=list)


class ExportFilter(str, Enum):
    """Supported filter scopes for Excel, PDF, and Print exports."""

    ALL = "ALL"
    MISSING = "MISSING"
    NEW = "NEW"
    CHANGED = "CHANGED"
    MATCHED = "MATCHED"
    INVALID = "INVALID"
    DUPLICATE = "DUPLICATE"


class PrintReportDataResponse(BaseModel):
    """Structured dataset rendered by the browser Print / Save-as-PDF report view."""

    title: str
    comparison_id: str
    workspace_id: str
    generated_at: datetime
    comparison_created_at: datetime
    algorithm_version: str
    baseline_filename: str
    target_filename: str
    classification_filter: ExportFilter = ExportFilter.ALL
    summary: ComparisonSummary
    configuration: Dict[str, object]
    enabled_comparison_fields: List[str] = Field(default_factory=list)
    disabled_comparison_fields: List[str] = Field(default_factory=list)
    field_rules: FieldComparisonRules
    diagnostics: ComparisonDiagnostics
    duplicate_groups: List[DuplicateGroupInfo] = Field(default_factory=list)
    records: List[ComparisonRecord] = Field(default_factory=list)
    total_matching_records: int = Field(default=0, ge=0)
    truncated: bool = Field(default=False)


class AutoCompareRequest(BaseModel):
    """Streamlined one-click automatic comparison payload."""

    file_a_sheet: Optional[str] = None
    file_b_sheet: Optional[str] = None
    identifier_column: Optional[str] = Field(
        default=None,
        description="Optional explicit matching column when automatic detection asks for user confirmation.",
    )


class AutoCompareCandidate(BaseModel):
    """Candidate common column scored during automatic ID column detection."""

    column_name: str
    target_column: str
    uniqueness_a: float = Field(..., ge=0.0, le=1.0)
    uniqueness_b: float = Field(..., ge=0.0, le=1.0)
    reason: str


class AutoCompareResponse(BaseModel):
    """Outcome of automatic matching: either completed comparison or matching-column prompt."""

    status: Literal["completed", "needs_identifier_selection"]
    comparison: Optional[ComparisonSummaryResponse] = None
    identifier_column: Optional[str] = None
    message: str = ""
    candidates: List[AutoCompareCandidate] = Field(default_factory=list)


class ResultMutationResponse(BaseModel):
    """Confirmation payload after deleting or restoring a result row (supports immediate undo)."""

    status: Literal["deleted", "restored"]
    comparison_id: str
    workspace_id: str
    result_id: str
    record: ComparisonRecord
    summary: ComparisonSummary


class ColumnMutationResponse(BaseModel):
    """Confirmation payload after deleting or restoring an entire column."""

    status: Literal["deleted", "restored"]
    comparison_id: str
    workspace_id: str
    column_name: str
    affected_records: int = Field(default=0, ge=0)
    columns: List[str] = Field(default_factory=list)


class StatelessCompareResponse(BaseModel):
    """Complete single-request stateless comparison result held temporarily in browser memory."""

    status: Literal["completed", "needs_identifier_selection"]
    comparison: Optional[ComparisonSummaryResponse] = None
    identifier_column: Optional[str] = None
    columns: List[str] = Field(default_factory=list)
    missing_records: List[ComparisonRecord] = Field(default_factory=list)
    message: str = ""
    candidates: List[AutoCompareCandidate] = Field(default_factory=list)


class StatelessExportRequest(BaseModel):
    """Stateless export payload containing active browser-memory missing records & visible columns."""

    comparison_id: str = Field(..., min_length=4, max_length=80)
    workspace_id: str = Field(default="stateless", min_length=1, max_length=80)
    baseline_filename: str = Field(default="File A")
    target_filename: str = Field(default="File B")
    identifier_column: str = Field(default="")
    columns: List[str] = Field(default_factory=list)
    deleted_columns: List[str] = Field(default_factory=list)
    summary: ComparisonSummary
    configuration: Dict[str, object] = Field(default_factory=dict)
    field_rules: FieldComparisonRules = Field(default_factory=FieldComparisonRules)
    diagnostics: Optional[ComparisonDiagnostics] = None
    created_at: datetime
    algorithm_version: str = Field(default="1.0.0")
    records: List[ComparisonRecord] = Field(default_factory=list)
