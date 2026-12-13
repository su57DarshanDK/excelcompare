# EXCELCOMPARE — API Specification

Base URL: `/api`

All responses use `application/json`. Every response includes an `X-Request-ID` header for log correlation. Uploaded files are referenced exclusively via opaque `workspace_id` and `workbook_id` tokens; filesystem paths are never exposed.

---

## 1. Standardized Error Envelope

All `4xx` and `5xx` responses conform to `ErrorResponse`:

```json
{
  "status": "error",
  "code": "INVALID_CONFIGURATION",
  "message": "Comparison configuration validation failed.",
  "details": [
    {
      "field": "identifier_columns",
      "issue": "Composite-key identification requires at least two identifier columns."
    }
  ],
  "request_id": "a1b2c3d4e5f6",
  "timestamp": "2026-12-13T18:00:00Z"
}
```

---

## 2. System Health Endpoint

### `GET /api/health`

Returns API operational status, SQLite connectivity, and active upload security constraints.

---

## 3. Phase 2 Workspace, Inspection, Preview & Configuration Endpoints

### `POST /api/workspaces`
Creates an isolated temporary comparison workspace with TTL expiration.

**Response `201 Created`:**
```json
{
  "workspace_id": "ws_a1b2c3d4e5f60708",
  "created_at": "2026-12-13T18:00:00Z",
  "expires_at": "2026-12-13T18:15:00Z",
  "ttl_seconds": 900
}
```

### `POST /api/workspaces/{workspace_id}/workbooks`
Multipart form upload (`slot`: `"file_a"` | `"file_b"`, `file`: `.xlsx` or `.xls` workbook).
Validates filename sanitization, extension allowlist, `MAX_UPLOAD_SIZE_MB` (25 MB default), magic-byte signatures, password protection, and workbook integrity, then returns worksheet metadata.

### `GET /api/workspaces/{workspace_id}/workbooks`
Lists staged `file_a` and `file_b` metadata and any saved workspace configuration.

### `GET /api/workspaces/{workspace_id}/workbooks/{workbook_id}/sheets`
Returns detailed worksheet summaries (`name`, `row_count`, `column_count`, `header_row_number`, `headers`, `is_empty`, `has_missing_headers`, `has_duplicate_headers`, `has_merged_headers`, `warnings`).

### `GET /api/workspaces/{workspace_id}/workbooks/{workbook_id}/preview`
Query params: `sheet_name` (optional), `page` (`>=1`, default `1`), `page_size` (`1..200`, default `50`), `search` (optional substring filter).
Returns paginated actual worksheet records with preserved leading zeros and empty-field indicators.

### `GET /api/workspaces/{workspace_id}/mapping-suggestions`
Query params: `sheet_a`, `sheet_b`.
Generates normalized header mapping suggestions across File A and File B, flagging ambiguous or partial-similarity matches with `requires_confirmation: true`.

### `POST /api/workspaces/{workspace_id}/configuration`
Validates and persists selected worksheets, column mappings, identification mode (`single` or `composite`), identification columns, and comparison fields without running final diff math.

### `DELETE /api/workspaces/{workspace_id}/workbooks/{workbook_id}`
Deletes a staged workbook file from the temporary workspace and clears its slot metadata.

---

## 4. Phase 3 Comparison Engine & Audit Endpoints

### `POST /api/workspaces/{workspace_id}/compare`
Executes the duplicate-aware deterministic comparison engine using the saved configuration in `workspace_id`.

Optional request body (`FieldComparisonRules`):
```json
{
  "field_rules": {
    "trim_field_whitespace": true,
    "case_sensitive_values": true,
    "normalize_numeric_values": false,
    "normalize_dates": true,
    "treat_blank_and_null_equal": true
  }
}
```

**Response `201 Created` (`ComparisonSummaryResponse`):** Returns `comparison_id`, mutually exclusive `summary` counts (`matched_records`, `changed_records`, `missing_records`, `new_records`, `invalid_file_a_records`, `invalid_file_b_records`) plus orthogonal `duplicate_groups` and `duplicate_rows`, `diagnostics` (`execution_time_ms`, `records_per_second`, `normalization_rules_applied`, `pairing_strategy`), and `algorithm_version`.

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}`
Returns `ComparisonSummaryResponse` (summary, configuration snapshot, diagnostics, and duplicate groups).

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}/results`
Query params:
- `classification`: `ALL` | `MATCHED` | `CHANGED` | `MISSING` | `NEW` | `INVALID` | `DUPLICATE`
- `duplicate_only`: boolean (`false`)
- `search`: substring search across keys, cell snapshots, field differences, and audit reasons
- `page`: `>= 1` (default `1`)
- `page_size`: `1..200` (default `50`)

Returns `PaginatedComparisonResultsResponse`.

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}/results/{result_id}`
Returns the full `ComparisonRecord` audit trail including original File A and File B row snapshots, Excel source sheet/row references, original & normalized keys, duplicate flags, field-level diffs, and classification explanation.

---

## 5. Phase 4 Configurable Comparison & Reporting Endpoints

> Workspace TTL and authorization isolation apply cleanly to every export endpoint. Expired workspaces return `410 WORKSPACE_EXPIRED`.

### `POST /api/workspaces/{workspace_id}/configuration` (Phase 4 Extensions)
Now accepts:
- `require_field_comparison`: boolean (`false` default). When `true`, `compared_fields` must contain at least 1 mapped comparison field (`422` validation error otherwise).
- `compared_fields`: explicit list of enabled mapped File A field names. Any mapped non-identifier columns omitted from `compared_fields` are recorded as disabled (`disabled_comparison_fields`) and excluded from `CHANGED` status evaluation while still preserved in all audit snapshots and reports.

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}/export/xlsx`
Query params:
- `classification` (optional `ExportFilter`): `ALL` (default) | `MISSING` | `NEW` | `CHANGED` | `MATCHED` | `INVALID` | `DUPLICATE`

Generates and streams a 10-worksheet OpenPyXL `.xlsx` report (`Executive Summary`, `Missing Records`, `New Records`, `Changed Records`, `Matching Records`, `Duplicate Records`, `Invalid Records`, `Field Differences`, `Comparison Configuration`, `Audit Details`) from persisted comparison results with spreadsheet formula-injection sanitization (`'=`/`'+`/`'-`/`'@`), freeze panes, auto-filters, conditional formatting, and safe attachment filename `excelcompare_{comparison_id}_{filter}.xlsx` (`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`).

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}/export/pdf`
Query params:
- `classification` (optional `ExportFilter`): `ALL` (default) | `MISSING` | `NEW` | `CHANGED` | `MATCHED` | `INVALID` | `DUPLICATE`

Generates and streams an A4 landscape ReportLab `.pdf` audit report (`application/pdf`, `excelcompare_{comparison_id}_{filter}.pdf`) containing ExcelCompare branding, source filenames, timestamps, executive counts, side-by-side previous/current field differences, duplicate & invalid summaries, saved configuration snapshot, methodology notes, repeating table headers, pagination safeguards (`DEFAULT_PDF_SECTION_ROW_LIMIT = 350`), and `Page X of Y` footers.

### `GET /api/workspaces/{workspace_id}/comparisons/{comparison_id}/export/print-data`
Query params:
- `classification` (optional `ExportFilter`): `ALL` (default) | `MISSING` | `NEW` | `CHANGED` | `MATCHED` | `INVALID` | `DUPLICATE`

Returns `PrintReportDataResponse` (`title`, `comparison_id`, `workspace_id`, `generated_at`, `comparison_created_at`, `algorithm_version`, `baseline_filename`, `target_filename`, `classification_filter`, `summary`, `configuration`, `enabled_comparison_fields`, `disabled_comparison_fields`, `field_rules`, `diagnostics`, `duplicate_groups`, `records`, `total_matching_records`, `truncated`) used by the dedicated A4 `@media print` browser report view.
