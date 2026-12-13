"""Professional 10-worksheet OpenPyXL Excel report exporter with formula-injection protection."""

from io import BytesIO
import json
from typing import Any, Iterable, List, Sequence

import openpyxl
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.schemas.comparison import (
    ComparisonRecord,
    ComparisonResult,
    ExportFilter,
    RecordClassification,
)

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

_HEADER_FILL = PatternFill(start_color="18181B", end_color="18181B", fill_type="solid")
_ACCENT_FILL = PatternFill(start_color="DC2626", end_color="DC2626", fill_type="solid")
_SUBHEADER_FILL = PatternFill(start_color="F4F4F5", end_color="F4F4F5", fill_type="solid")
_ZEBRA_FILL = PatternFill(start_color="FAFAFA", end_color="FAFAFA", fill_type="solid")

_CHANGED_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
_PREV_FILL = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
_CURR_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
_MISSING_FILL = PatternFill(start_color="FFE4E6", end_color="FFE4E6", fill_type="solid")
_NEW_FILL = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
_MATCHED_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
_INVALID_FILL = PatternFill(start_color="FECDD3", end_color="FECDD3", fill_type="solid")

_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
_SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="18181B")
_BODY_FONT = Font(name="Calibri", size=10, color="18181B")
_MONO_FONT = Font(name="Consolas", size=10, color="18181B")

_THIN_BORDER = Border(
    left=Side(style="thin", color="E4E4E7"),
    right=Side(style="thin", color="E4E4E7"),
    top=Side(style="thin", color="E4E4E7"),
    bottom=Side(style="thin", color="E4E4E7"),
)


def sanitize_excel_cell(value: Any) -> Any:
    """Escape formula-like string values to prevent spreadsheet formula injection."""
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    if text and (text[0] in _FORMULA_PREFIXES or text.lstrip().startswith(_FORMULA_PREFIXES)):
        return f"'{text}"
    return text


def filter_comparison_records(
    records: Sequence[ComparisonRecord], export_filter: ExportFilter
) -> List[ComparisonRecord]:
    """Filter ComparisonRecord items according to the requested ExportFilter."""
    if export_filter == ExportFilter.ALL:
        return list(records)
    if export_filter == ExportFilter.DUPLICATE:
        return [r for r in records if r.duplicate_flags.is_duplicate]
    return [r for r in records if r.classification.value == export_filter.value]


def _style_header_row(ws: Worksheet, row_idx: int, num_cols: int) -> None:
    ws.row_dimensions[row_idx].height = 24
    for col_idx in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = _THIN_BORDER


def _auto_fit_columns(ws: Worksheet, min_width: int = 12, max_width: int = 46) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longest = min_width
        for cell in col_cells[:300]:  # Sample top 300 rows for fast width sizing
            val = str(cell.value or "")
            longest = max(longest, min(max_width, len(val) + 4))
        ws.column_dimensions[col_letter].width = longest


def _apply_classification_conditional_formatting(
    ws: Worksheet, col_letter: str, max_row: int
) -> None:
    if max_row < 2:
        return
    cell_range = f"{col_letter}2:{col_letter}{max_row}"
    rules = [
        ('"MATCHED"', _MATCHED_FILL),
        ('"CHANGED"', _CHANGED_FILL),
        ('"MISSING"', _MISSING_FILL),
        ('"NEW"', _NEW_FILL),
        ('"INVALID"', _INVALID_FILL),
    ]
    for formula_val, fill in rules:
        ws.conditional_formatting.add(
            cell_range,
            CellIsRule(operator="equal", formula=[formula_val], fill=fill),
        )


def _format_original_row(row_dict: dict[str, str] | None) -> str:
    if not row_dict:
        return ""
    return json.dumps(row_dict, ensure_ascii=False)


def _build_record_sheet(
    wb: openpyxl.Workbook,
    title: str,
    records: Sequence[ComparisonRecord],
    *,
    highlight_fill: PatternFill | None = None,
) -> Worksheet:
    ws = wb.create_sheet(title=title)
    headers = [
        "Result ID",
        "Classification",
        "Is Duplicate",
        "Duplicate Group ID",
        "Relationship",
        "File A Sheet",
        "File A Row",
        "File B Sheet",
        "File B Row",
        "Identification Key",
        "Changed Fields",
        "Previous -> Current Summary",
        "Original File A Values",
        "Original File B Values",
        "Classification Reason",
    ]
    ws.append(headers)
    _style_header_row(ws, 1, len(headers))
    ws.freeze_panes = "A2"

    for idx, rec in enumerate(records, start=2):
        changed_fields = ", ".join(d.field_name for d in rec.field_differences)
        diff_summary = " | ".join(
            f"{d.field_name}: {d.previous_value} -> {d.current_value}"
            for d in rec.field_differences
        )
        row_values = [
            sanitize_excel_cell(rec.result_id),
            sanitize_excel_cell(rec.classification.value),
            "YES" if rec.duplicate_flags.is_duplicate else "NO",
            sanitize_excel_cell(rec.duplicate_flags.duplicate_group_id or ""),
            sanitize_excel_cell(rec.matching_relationship.value),
            sanitize_excel_cell(rec.file_a_sheet or ""),
            rec.file_a_row if rec.file_a_row is not None else "",
            sanitize_excel_cell(rec.file_b_sheet or ""),
            rec.file_b_row if rec.file_b_row is not None else "",
            sanitize_excel_cell(rec.original_key_display),
            sanitize_excel_cell(changed_fields),
            sanitize_excel_cell(diff_summary),
            sanitize_excel_cell(_format_original_row(rec.file_a_original)),
            sanitize_excel_cell(_format_original_row(rec.file_b_original)),
            sanitize_excel_cell(rec.reason),
        ]
        ws.append(row_values)

        row_fill = highlight_fill or (_ZEBRA_FILL if idx % 2 == 1 else None)
        for col_i in range(1, len(headers) + 1):
            c = ws.cell(row=idx, column=col_i)
            c.font = _MONO_FONT if col_i in (1, 4, 7, 9, 10) else _BODY_FONT
            c.border = _THIN_BORDER
            c.alignment = Alignment(vertical="top", wrap_text=False)
            if col_i in (7, 9) and isinstance(c.value, int):
                c.number_format = "#,##0"
            if row_fill is not None:
                c.fill = row_fill

    if records:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(records) + 1}"
        _apply_classification_conditional_formatting(ws, "B", len(records) + 1)
    _auto_fit_columns(ws)
    return ws


class ExcelComparisonExporter:
    """Exports a ComparisonResult into a styled 10-worksheet .xlsx workbook."""

    def export_bytes(
        self,
        result: ComparisonResult,
        export_filter: ExportFilter = ExportFilter.ALL,
    ) -> bytes:
        wb = openpyxl.Workbook()
        filtered_records = filter_comparison_records(result.results, export_filter)
        filtered_ids = {r.result_id for r in filtered_records}

        # 1. Executive Summary (default active sheet)
        ws_exec = wb.active
        ws_exec.title = "Executive Summary"
        self._populate_executive_summary(ws_exec, result, export_filter, len(filtered_records))

        # 2..7 Classification Worksheets
        _build_record_sheet(
            wb,
            "Missing Records",
            [r for r in filtered_records if r.classification == RecordClassification.MISSING],
            highlight_fill=_MISSING_FILL,
        )
        _build_record_sheet(
            wb,
            "New Records",
            [r for r in filtered_records if r.classification == RecordClassification.NEW],
            highlight_fill=_NEW_FILL,
        )
        _build_record_sheet(
            wb,
            "Changed Records",
            [r for r in filtered_records if r.classification == RecordClassification.CHANGED],
            highlight_fill=_CHANGED_FILL,
        )
        _build_record_sheet(
            wb,
            "Matching Records",
            [r for r in filtered_records if r.classification == RecordClassification.MATCHED],
        )
        _build_record_sheet(
            wb,
            "Duplicate Records",
            [r for r in filtered_records if r.duplicate_flags.is_duplicate],
            highlight_fill=_CHANGED_FILL,
        )
        _build_record_sheet(
            wb,
            "Invalid Records",
            [r for r in filtered_records if r.classification == RecordClassification.INVALID],
            highlight_fill=_INVALID_FILL,
        )

        # 8. Field Differences
        self._build_field_differences_sheet(wb, filtered_records)

        # 9. Comparison Configuration
        self._build_configuration_sheet(wb, result)

        # 10. Audit Details (complete filtered audit rows)
        _build_record_sheet(
            wb,
            "Audit Details",
            [r for r in result.results if r.result_id in filtered_ids],
        )

        buf = BytesIO()
        wb.save(buf)
        wb.close()
        return buf.getvalue()

    def _populate_executive_summary(
        self,
        ws: Worksheet,
        result: ComparisonResult,
        export_filter: ExportFilter,
        exported_count: int,
    ) -> None:
        ws.merge_cells("A1:D1")
        title_cell = ws["A1"]
        title_cell.value = "EXCELCOMPARE — Period Comparison Executive Summary"
        title_cell.fill = _ACCENT_FILL
        title_cell.font = _TITLE_FONT
        title_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 30

        meta_rows: List[Sequence[Any]] = [
            ("Comparison ID", result.comparison_id, "Workspace ID", result.workspace_id),
            (
                "Baseline (File A)",
                result.baseline_filename or "File A",
                "Target (File B)",
                result.target_filename or "File B",
            ),
            (
                "Executed At (UTC)",
                result.created_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "Algorithm Version",
                result.algorithm_version,
            ),
            (
                "Export Filter Scope",
                export_filter.value,
                "Exported Record Rows",
                exported_count,
            ),
            (
                "Enabled Comparison Fields",
                ", ".join(result.configuration.get("compared_fields", [])) or "None",
                "Disabled Comparison Fields",
                ", ".join(result.disabled_comparison_fields) or "None",
            ),
        ]

        row_cursor = 3
        for k1, v1, k2, v2 in meta_rows:
            ws.cell(row=row_cursor, column=1, value=k1).font = _SECTION_FONT
            ws.cell(row=row_cursor, column=2, value=sanitize_excel_cell(v1)).font = _BODY_FONT
            ws.cell(row=row_cursor, column=3, value=k2).font = _SECTION_FONT
            c4 = ws.cell(row=row_cursor, column=4, value=sanitize_excel_cell(v2))
            c4.font = _BODY_FONT
            if isinstance(v2, int):
                c4.number_format = "#,##0"
            for c_i in range(1, 5):
                ws.cell(row=row_cursor, column=c_i).border = _THIN_BORDER
                if c_i in (1, 3):
                    ws.cell(row=row_cursor, column=c_i).fill = _SUBHEADER_FILL
            row_cursor += 1

        row_cursor += 1
        ws.cell(row=row_cursor, column=1, value="Classification Metric").font = _HEADER_FONT
        ws.cell(row=row_cursor, column=2, value="Count").font = _HEADER_FONT
        ws.cell(row=row_cursor, column=3, value="Definition").font = _HEADER_FONT
        _style_header_row(ws, row_cursor, 3)

        summary = result.summary
        kpi_rows = [
            ("Total File A Records", summary.total_file_a_records, "Populated data rows in baseline period"),
            ("Total File B Records", summary.total_file_b_records, "Populated data rows in target period"),
            ("Matched Records", summary.matched_records, "Matching identification key with 0 enabled field changes"),
            ("Changed Records", summary.changed_records, "Matching identification key with 1+ enabled field changes"),
            ("Missing Records", summary.missing_records, "Unmatched File A occurrences absent in File B"),
            ("New Records", summary.new_records, "Unmatched File B occurrences newly appearing"),
            ("Duplicate Groups", summary.duplicate_groups, "Distinct identification keys repeated on File A and/or File B"),
            ("Duplicate Rows (Orthogonal)", summary.duplicate_rows, "Result rows carrying a duplicate diagnostic flag"),
            ("Invalid Key Rows (File A)", summary.invalid_file_a_records, "File A rows with blank/missing identification keys"),
            ("Invalid Key Rows (File B)", summary.invalid_file_b_records, "File B rows with blank/missing identification keys"),
        ]

        for label, count, desc in kpi_rows:
            row_cursor += 1
            ws.cell(row=row_cursor, column=1, value=label).font = _BODY_FONT
            c_val = ws.cell(row=row_cursor, column=2, value=count)
            c_val.font = _MONO_FONT
            c_val.number_format = "#,##0"
            ws.cell(row=row_cursor, column=3, value=desc).font = _BODY_FONT
            for c_i in range(1, 4):
                ws.cell(row=row_cursor, column=c_i).border = _THIN_BORDER

        ws.freeze_panes = "A3"
        _auto_fit_columns(ws, min_width=18, max_width=54)

    def _build_field_differences_sheet(
        self, wb: openpyxl.Workbook, records: Iterable[ComparisonRecord]
    ) -> None:
        ws = wb.create_sheet(title="Field Differences")
        headers = [
            "Result ID",
            "Identification Key",
            "File A Field",
            "File B Field",
            "Previous Value (File A)",
            "Current Value (File B)",
            "File A Row",
            "File B Row",
            "Applied Rules",
        ]
        ws.append(headers)
        _style_header_row(ws, 1, len(headers))
        ws.freeze_panes = "A2"

        row_count = 0
        for rec in records:
            for diff in rec.field_differences:
                row_count += 1
                row_idx = row_count + 1
                ws.append(
                    [
                        sanitize_excel_cell(rec.result_id),
                        sanitize_excel_cell(rec.original_key_display),
                        sanitize_excel_cell(diff.field_name),
                        sanitize_excel_cell(diff.target_field_name),
                        sanitize_excel_cell(diff.previous_value),
                        sanitize_excel_cell(diff.current_value),
                        diff.file_a_row,
                        diff.file_b_row,
                        sanitize_excel_cell(", ".join(diff.applied_rules)),
                    ]
                )
                for col_i in range(1, len(headers) + 1):
                    c = ws.cell(row=row_idx, column=col_i)
                    c.font = _MONO_FONT if col_i in (1, 2, 5, 6, 7, 8) else _BODY_FONT
                    c.border = _THIN_BORDER
                ws.cell(row=row_idx, column=5).fill = _PREV_FILL
                ws.cell(row=row_idx, column=6).fill = _CURR_FILL
                ws.cell(row=row_idx, column=7).number_format = "#,##0"
                ws.cell(row=row_idx, column=8).number_format = "#,##0"

        if row_count > 0:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{row_count + 1}"
        _auto_fit_columns(ws)

    def _build_configuration_sheet(
        self, wb: openpyxl.Workbook, result: ComparisonResult
    ) -> None:
        ws = wb.create_sheet(title="Comparison Configuration")
        headers = ["Configuration Parameter", "Value"]
        ws.append(headers)
        _style_header_row(ws, 1, 2)
        ws.freeze_panes = "A2"

        cfg = result.configuration
        rows = [
            ("Comparison ID", result.comparison_id),
            ("Workspace ID", result.workspace_id),
            ("Algorithm Version", result.algorithm_version),
            ("Executed At (UTC)", result.created_at.isoformat()),
            ("Baseline Filename", result.baseline_filename),
            ("Baseline Worksheet", cfg.get("file_a_sheet", "")),
            ("Target Filename", result.target_filename),
            ("Target Worksheet", cfg.get("file_b_sheet", "")),
            ("Identification Mode", cfg.get("identifier_mode", "")),
            ("Identification Columns", ", ".join(cfg.get("identifier_columns", []))),
            ("Enabled Comparison Fields", ", ".join(cfg.get("compared_fields", [])) or "None"),
            ("Disabled Comparison Fields", ", ".join(result.disabled_comparison_fields) or "None"),
            ("Case-Sensitive IDs", str(cfg.get("case_sensitive_ids", False))),
            ("Trim ID Whitespace", str(cfg.get("trim_whitespace", True))),
            ("Field Rules", json.dumps(result.field_rules.model_dump(mode="json"))),
            ("Normalization Rules Applied", ", ".join(result.diagnostics.normalization_rules_applied)),
            ("Pairing Strategy", result.diagnostics.pairing_strategy),
            ("Execution Time (ms)", result.diagnostics.execution_time_ms),
            ("Records Per Second", result.diagnostics.records_per_second),
            ("Column Mappings (JSON)", json.dumps(cfg.get("column_mappings", []))),
        ]
        for idx, (param, val) in enumerate(rows, start=2):
            ws.cell(row=idx, column=1, value=param).font = _SECTION_FONT
            ws.cell(row=idx, column=2, value=sanitize_excel_cell(val)).font = _BODY_FONT
            ws.cell(row=idx, column=1).border = _THIN_BORDER
            ws.cell(row=idx, column=2).border = _THIN_BORDER
            if idx % 2 == 1:
                ws.cell(row=idx, column=1).fill = _ZEBRA_FILL
                ws.cell(row=idx, column=2).fill = _ZEBRA_FILL
        _auto_fit_columns(ws, min_width=24, max_width=70)
