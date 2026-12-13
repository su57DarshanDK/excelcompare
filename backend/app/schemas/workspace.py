"""Pydantic schemas for Phase 2 workspace, workbook inspection, preview, and configuration."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.comparison import ColumnMapping, IdentifierMode


class WorkbookSlot(str, Enum):
    """Supported period upload slots within a comparison workspace."""

    FILE_A = "file_a"
    FILE_B = "file_b"


class HeaderColumnInfo(BaseModel):
    """Metadata describing a single column extracted from a worksheet header row."""

    key: str = Field(..., description="Unique column identifier within the worksheet.")
    name: str = Field(..., description="Original display header text.")
    normalized_name: str = Field(..., description="Normalized header used for suggestions.")
    index: int = Field(..., ge=0, description="Zero-based column index.")
    is_duplicate: bool = Field(default=False)
    is_missing_header: bool = Field(default=False)


class WorksheetSummary(BaseModel):
    """Inspection summary for an individual worksheet inside a workbook."""

    name: str
    row_count: int = Field(..., ge=0, description="Number of populated data rows.")
    column_count: int = Field(..., ge=0, description="Number of detected columns.")
    header_row_number: Optional[int] = Field(
        default=None, description="1-based Excel row number containing headers."
    )
    headers: List[HeaderColumnInfo] = Field(default_factory=list)
    is_empty: bool = Field(default=False)
    has_missing_headers: bool = Field(default=False)
    has_duplicate_headers: bool = Field(default=False)
    duplicate_header_names: List[str] = Field(default_factory=list)
    has_merged_headers: bool = Field(default=False)
    warnings: List[str] = Field(default_factory=list)


class StagedWorkbookSummary(BaseModel):
    """Opaque workbook summary returned to the client (never exposes filesystem paths)."""

    workbook_id: str
    slot: WorkbookSlot
    original_filename: str
    extension: str
    declared_extension: Optional[str] = None
    detected_format: Optional[str] = None
    size_bytes: int = Field(..., ge=1)
    sha256_digest: str
    uploaded_at: datetime
    sheet_count: int = Field(..., ge=0)
    selected_sheet: Optional[str] = None
    sheets: List[WorksheetSummary] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class WorkspaceCreateResponse(BaseModel):
    """Response returned when initializing a temporary comparison workspace."""

    workspace_id: str
    created_at: datetime
    expires_at: datetime
    ttl_seconds: int


class WorkspaceWorkbooksResponse(BaseModel):
    """All staged workbooks and saved configuration for a workspace."""

    workspace_id: str
    created_at: datetime
    expires_at: datetime
    workbooks: Dict[str, Optional[StagedWorkbookSummary]]
    configuration: Optional["WorkspaceConfigurationRequest"] = None


class SheetsListResponse(BaseModel):
    """Worksheet list for a specific staged workbook."""

    workspace_id: str
    workbook_id: str
    original_filename: str
    sheets: List[WorksheetSummary]


class PreviewRow(BaseModel):
    """Single populated Excel record in paginated preview."""

    row_number: int = Field(..., ge=1, description="Original 1-based Excel row number.")
    cells: Dict[str, str] = Field(
        default_factory=dict,
        description="Stringified cell values keyed by HeaderColumnInfo.key.",
    )
    empty_fields: List[str] = Field(default_factory=list)


class WorksheetPreviewResponse(BaseModel):
    """Paginated slice of actual worksheet data."""

    workspace_id: str
    workbook_id: str
    slot: WorkbookSlot
    sheet_name: str
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1)
    total_records: int = Field(..., ge=0)
    filtered_records: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=1)
    total_columns: int = Field(..., ge=0)
    columns: List[HeaderColumnInfo] = Field(default_factory=list)
    rows: List[PreviewRow] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class MappingSuggestion(BaseModel):
    """Suggested column pairing across File A and File B."""

    source_column: str
    target_column: str
    confidence: str = Field(..., description="exact_normalized | token_similarity | ambiguous")
    requires_confirmation: bool = Field(default=True)
    reason: str


class MappingSuggestionsResponse(BaseModel):
    """Automatic header mapping suggestions and unmapped header diagnostics."""

    workspace_id: str
    sheet_a: str
    sheet_b: str
    suggestions: List[MappingSuggestion] = Field(default_factory=list)
    unmapped_source_columns: List[str] = Field(default_factory=list)
    unmapped_target_columns: List[str] = Field(default_factory=list)


class WorkspaceConfigurationRequest(BaseModel):
    """Validated Phase 2 configuration payload (no comparison calculation yet)."""

    file_a_sheet: str = Field(..., min_length=1)
    file_b_sheet: str = Field(..., min_length=1)
    identifier_mode: IdentifierMode = Field(default=IdentifierMode.SINGLE)
    identifier_columns: List[str] = Field(
        ...,
        min_length=1,
        description="Selected File A column keys participating in record identification.",
    )
    column_mappings: List[ColumnMapping] = Field(
        ...,
        min_length=1,
        description="Explicit user-confirmed column pairings between File A and File B.",
    )
    compared_fields: List[str] = Field(
        default_factory=list,
        description="Selected File A column keys to compare for value changes.",
    )
    require_field_comparison: bool = Field(
        default=False,
        description="Require at least one enabled comparison field for field-level change detection.",
    )
    case_sensitive_ids: bool = Field(default=False)
    trim_whitespace: bool = Field(default=True)

    @model_validator(mode="after")
    def validate_identifier_rules(self) -> "WorkspaceConfigurationRequest":
        if self.identifier_mode == IdentifierMode.SINGLE and len(self.identifier_columns) != 1:
            raise ValueError(
                "Single-column identification requires exactly 1 identification column."
            )
        if self.identifier_mode == IdentifierMode.COMPOSITE and len(self.identifier_columns) < 2:
            raise ValueError(
                "Composite-key identification requires at least 2 identification columns."
            )
        if self.require_field_comparison and len(self.compared_fields) == 0:
            raise ValueError(
                "At least one comparison field must be selected when field-level change detection is enabled."
            )
        return self


class ConfigurationValidationResponse(BaseModel):
    """Confirmation returned after validating and persisting workspace configuration."""

    status: str = Field(default="valid")
    workspace_id: str
    saved_at: datetime
    summary: WorkspaceConfigurationRequest
    warnings: List[str] = Field(default_factory=list)
    ready_for_comparison: bool = Field(default=True)


class WorkbookDeleteResponse(BaseModel):
    """Confirmation returned when removing a staged workbook."""

    status: str = Field(default="deleted")
    workspace_id: str
    workbook_id: str
    slot: WorkbookSlot


class RegisterBlobWorkbookRequest(BaseModel):
    """Payload used when registering a workbook uploaded directly to private Vercel Blob."""

    slot: WorkbookSlot
    blob_url: str = Field(..., min_length=12, max_length=1024)
    original_filename: str = Field(..., min_length=1, max_length=255)
    size_bytes: int | None = Field(default=None, ge=1)
