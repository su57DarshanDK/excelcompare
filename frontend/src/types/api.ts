export interface DatabaseHealth {
  status: 'connected' | 'error' | string;
  engine: string;
}

export interface StorageHealth {
  mode: 'vercel_blob' | 'local_temp' | 'unconfigured' | string;
  configured?: boolean;
  auth_mode?: 'read_write_token' | 'oidc' | 'local_temp' | 'unconfigured' | string;
  direct_upload_enabled: boolean;
  direct_upload_threshold_mb: number;
}

export interface UploadPolicySummary {
  max_upload_size_mb: number;
  allowed_extensions: string[];
  source_files_immutable: boolean;
  auto_cleanup_enabled: boolean;
}

export interface HealthResponse {
  status: 'ok' | 'degraded' | string;
  service: string;
  version: string;
  environment: string;
  phase: string;
  timestamp: string;
  database: DatabaseHealth;
  storage?: StorageHealth | null;
  upload_policy: UploadPolicySummary;
  postgres_configured?: boolean;
  postgres_reachable?: boolean;
  blob_configured?: boolean;
  configuration_errors?: string[];
}

export interface ErrorDetail {
  field?: string | null;
  issue: string;
}

export interface ApiErrorResponse {
  status: 'error';
  code: string;
  message: string;
  details: ErrorDetail[];
  request_id: string;
  timestamp: string;
}

export type IdentifierMode = 'single' | 'composite';

export interface ColumnMapping {
  source_column: string;
  target_column: string;
  is_identifier: boolean;
  compare_values: boolean;
}

export interface ComparisonJobSummary {
  id: string;
  title: string;
  baseline_filename: string;
  target_filename: string;
  identifier_mode: IdentifierMode;
  status: 'pending' | 'completed' | 'failed';
  created_at: string;
}

export type WorkbookSlot = 'file_a' | 'file_b';

export interface HeaderColumnInfo {
  key: string;
  name: string;
  normalized_name: string;
  index: number;
  is_duplicate: boolean;
  is_missing_header: boolean;
}

export interface WorksheetSummary {
  name: string;
  row_count: number;
  column_count: number;
  header_row_number: number | null;
  headers: HeaderColumnInfo[];
  is_empty: boolean;
  has_missing_headers: boolean;
  has_duplicate_headers: boolean;
  duplicate_header_names: string[];
  has_merged_headers: boolean;
  warnings: string[];
}

export interface StagedWorkbookSummary {
  workbook_id: string;
  slot: WorkbookSlot;
  original_filename: string;
  extension: string;
  declared_extension?: string | null;
  detected_format?: string | null;
  size_bytes: number;
  sha256_digest: string;
  uploaded_at: string;
  sheet_count: number;
  selected_sheet: string | null;
  sheets: WorksheetSummary[];
  warnings: string[];
}

export interface WorkspaceCreateResponse {
  workspace_id: string;
  created_at: string;
  expires_at: string;
  ttl_seconds: number;
}

export interface WorkspaceConfigurationRequest {
  file_a_sheet: string;
  file_b_sheet: string;
  identifier_mode: IdentifierMode;
  identifier_columns: string[];
  column_mappings: ColumnMapping[];
  compared_fields: string[];
  require_field_comparison?: boolean;
  case_sensitive_ids: boolean;
  trim_whitespace: boolean;
}

export interface WorkspaceWorkbooksResponse {
  workspace_id: string;
  created_at: string;
  expires_at: string;
  workbooks: Record<string, StagedWorkbookSummary | null>;
  configuration: WorkspaceConfigurationRequest | null;
}

export interface SheetsListResponse {
  workspace_id: string;
  workbook_id: string;
  original_filename: string;
  sheets: WorksheetSummary[];
}

export interface PreviewRow {
  row_number: number;
  cells: Record<string, string>;
  empty_fields: string[];
}

export interface WorksheetPreviewResponse {
  workspace_id: string;
  workbook_id: string;
  slot: WorkbookSlot;
  sheet_name: string;
  page: number;
  page_size: number;
  total_records: number;
  filtered_records: number;
  total_pages: number;
  total_columns: number;
  columns: HeaderColumnInfo[];
  rows: PreviewRow[];
  warnings: string[];
}

export interface MappingSuggestion {
  source_column: string;
  target_column: string;
  confidence: 'exact_normalized' | 'token_similarity' | 'ambiguous' | string;
  requires_confirmation: boolean;
  reason: string;
}

export interface MappingSuggestionsResponse {
  workspace_id: string;
  sheet_a: string;
  sheet_b: string;
  suggestions: MappingSuggestion[];
  unmapped_source_columns: string[];
  unmapped_target_columns: string[];
}

export interface ConfigurationValidationResponse {
  status: string;
  workspace_id: string;
  saved_at: string;
  summary: WorkspaceConfigurationRequest;
  warnings: string[];
  ready_for_comparison: boolean;
}

export interface WorkbookDeleteResponse {
  status: string;
  workspace_id: string;
  workbook_id: string;
  slot: WorkbookSlot;
}

export type RecordClassification =
  | 'MATCHED'
  | 'CHANGED'
  | 'MISSING'
  | 'NEW'
  | 'INVALID';

export type ClassificationFilter = RecordClassification | 'ALL' | 'DUPLICATE';

export type MatchingRelationship =
  | 'one_to_one'
  | 'one_to_many'
  | 'many_to_one'
  | 'many_to_many'
  | 'unmatched_baseline'
  | 'unmatched_target'
  | 'invalid_key';

export interface FieldComparisonRules {
  trim_field_whitespace: boolean;
  case_sensitive_values: boolean;
  normalize_numeric_values: boolean;
  normalize_dates: boolean;
  treat_blank_and_null_equal: boolean;
}

export interface DuplicateFlags {
  is_duplicate: boolean;
  is_duplicate_in_file_a: boolean;
  is_duplicate_in_file_b: boolean;
  duplicate_group_id: string | null;
  file_a_occurrence_count: number;
  file_b_occurrence_count: number;
}

export interface DuplicateGroupInfo {
  duplicate_group_id: string;
  normalized_key: string;
  original_key_display: string;
  file_a_count: number;
  file_b_count: number;
  file_a_rows: number[];
  file_b_rows: number[];
  matched_pairs_count: number;
  unmatched_file_a_count: number;
  unmatched_file_b_count: number;
  summary: string;
}

export interface FieldDifference {
  field_name: string;
  target_field_name: string;
  previous_value: string;
  current_value: string;
  file_a_row: number;
  file_b_row: number;
  applied_rules: string[];
}

export interface ComparisonRecord {
  sl_no?: number | null;
  result_id: string;
  classification: RecordClassification;
  duplicate_flags: DuplicateFlags;
  file_a_sheet: string | null;
  file_b_sheet: string | null;
  file_a_row: number | null;
  file_b_row: number | null;
  file_a_original: Record<string, string> | null;
  file_b_original: Record<string, string> | null;
  original_key: Record<string, string>;
  original_key_display: string;
  normalized_key: string | null;
  matching_relationship: MatchingRelationship;
  field_differences: FieldDifference[];
  reason: string;
}

export interface ComparisonSummary {
  total_file_a_records: number;
  total_file_b_records: number;
  matched_records: number;
  changed_records: number;
  missing_records: number;
  new_records: number;
  duplicate_groups: number;
  duplicate_rows: number;
  invalid_file_a_records: number;
  invalid_file_b_records: number;
}

export interface ComparisonDiagnostics {
  execution_time_ms: number;
  records_per_second: number;
  normalization_rules_applied: string[];
  pairing_strategy: string;
  duplicate_pairing_fallback_groups: number;
  warnings: string[];
}

export interface ComparisonSummaryResponse {
  comparison_id: string;
  workspace_id: string;
  status: string;
  baseline_filename?: string;
  target_filename?: string;
  disabled_comparison_fields?: string[];
  summary: ComparisonSummary;
  configuration: Record<string, unknown>;
  field_rules: FieldComparisonRules;
  diagnostics: ComparisonDiagnostics;
  duplicate_groups: DuplicateGroupInfo[];
  created_at: string;
  algorithm_version: string;
}

export interface PrintReportDataResponse {
  title: string;
  comparison_id: string;
  workspace_id: string;
  generated_at: string;
  comparison_created_at: string;
  algorithm_version: string;
  baseline_filename: string;
  target_filename: string;
  classification_filter: ClassificationFilter;
  summary: ComparisonSummary;
  configuration: Record<string, unknown>;
  enabled_comparison_fields: string[];
  disabled_comparison_fields: string[];
  field_rules: FieldComparisonRules;
  diagnostics: ComparisonDiagnostics;
  duplicate_groups: DuplicateGroupInfo[];
  records: ComparisonRecord[];
  total_matching_records: number;
  truncated: boolean;
}

export interface PaginatedComparisonResultsResponse {
  comparison_id: string;
  workspace_id: string;
  page: number;
  page_size: number;
  total_items: number;
  filtered_items: number;
  total_pages: number;
  items: ComparisonRecord[];
}

export interface AutoCompareRequest {
  file_a_sheet?: string | null;
  file_b_sheet?: string | null;
  identifier_column?: string | null;
}

export interface AutoCompareCandidate {
  column_name: string;
  target_column: string;
  uniqueness_a: number;
  uniqueness_b: number;
  reason: string;
}

export interface AutoCompareResponse {
  status: 'completed' | 'needs_identifier_selection';
  comparison: ComparisonSummaryResponse | null;
  identifier_column: string | null;
  message: string;
  candidates: AutoCompareCandidate[];
}

export interface ResultMutationResponse {
  status: 'deleted' | 'restored';
  comparison_id: string;
  workspace_id: string;
  result_id: string;
  record: ComparisonRecord;
  summary: ComparisonSummary;
}

export interface ComparisonHistoryItem {
  comparison_id: string;
  workspace_id: string | null;
  compared_at: string;
  file_a_filename: string;
  file_b_filename: string;
  total_file_a_records: number;
  total_file_b_records: number;
  found_in_both_count: number;
  missing_records_count: number;
}

export interface ComparisonHistoryResponse {
  items: ComparisonHistoryItem[];
}

export interface ColumnMutationResponse {
  status: 'deleted' | 'restored';
  comparison_id: string;
  workspace_id: string;
  column_name: string;
  affected_records: number;
  columns: string[];
}
