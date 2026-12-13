"""Missing-records OpenPyXL Excel exporter with SL No. and preserved File A Row No."""

from io import BytesIO
from typing import Any, List, Sequence

import openpyxl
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
_MISSING_FILL = PatternFill(start_color="FFF1F2", end_color="FFF1F2", fill_type="solid")

_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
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
    """Filter ComparisonRecord items, defaulting strictly to File A Missing records."""
    if export_filter in (ExportFilter.ALL, ExportFilter.MISSING):
        return [r for r in records if r.classification == RecordClassification.MISSING]
    if export_filter == ExportFilter.DUPLICATE:
        return [r for r in records if r.duplicate_flags.is_duplicate]
    return [r for r in records if r.classification.value == export_filter.value]


def extract_ordered_file_a_columns(
    result: ComparisonResult, records: Sequence[ComparisonRecord]
) -> List[str]:
    """Order visible File A columns cleanly, respecting deleted columns and original order."""
    deleted_set = {str(c) for c in (result.configuration.get("deleted_columns") or [])}
    configured_order = [
        str(c)
        for c in (result.configuration.get("column_order") or [])
        if str(c) not in deleted_set
    ]

    raw_order: List[str] = []
    seen: set[str] = set()
    for rec in records:
        if not rec.file_a_original:
            continue
        for key in rec.file_a_original.keys():
            if key not in seen and key not in deleted_set:
                seen.add(key)
                raw_order.append(key)

    if configured_order:
        in_records = [c for c in configured_order if c in seen]
        extras = [c for c in raw_order if c not in set(in_records)]
        ordered = [*in_records, *extras]
        if ordered or records:
            return ordered

    id_cols = [
        str(c)
        for c in (result.configuration.get("identifier_columns") or [])
        if str(c) in seen and str(c) not in deleted_set
    ]
    remaining = [c for c in raw_order if c not in set(id_cols)]
    ordered = [*id_cols, *remaining]
    if not ordered and not records and result.configuration.get("identifier_columns"):
        ordered = [
            str(c)
            for c in result.configuration.get("identifier_columns", [])
            if str(c) not in deleted_set
        ]
    return ordered


def _style_header_row(ws: Worksheet, row_idx: int, num_cols: int) -> None:
    ws.row_dimensions[row_idx].height = 24
    for col_idx in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=col_idx)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = _THIN_BORDER


def _auto_fit_columns(ws: Worksheet, min_width: int = 12, max_width: int = 44) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longest = min_width
        for cell in col_cells[:500]:
            val = str(cell.value or "")
            longest = max(longest, min(max_width, len(val) + 4))
        ws.column_dimensions[col_letter].width = longest


class ExcelComparisonExporter:
    """Exports ONLY File A Missing records with SL No. and original File A Row No."""

    def export_bytes(
        self,
        result: ComparisonResult,
        export_filter: ExportFilter = ExportFilter.MISSING,
        records_override: Sequence[ComparisonRecord] | None = None,
    ) -> bytes:
        wb = openpyxl.Workbook()
        if records_override is not None:
            missing_recs = list(records_override)
        else:
            missing_recs = [
                r
                for r in filter_comparison_records(result.results, ExportFilter.MISSING)
            ]

        ordered_cols = extract_ordered_file_a_columns(result, missing_recs)

        ws_missing = wb.active
        ws_missing.title = "Missing Records"
        self._populate_missing_sheet(ws_missing, missing_recs, ordered_cols)

        ws_summary = wb.create_sheet(title="Summary")
        self._populate_summary(ws_summary, result, len(missing_recs))

        buf = BytesIO()
        wb.save(buf)
        wb.close()
        return buf.getvalue()

    def _populate_missing_sheet(
        self,
        ws: Worksheet,
        records: Sequence[ComparisonRecord],
        ordered_cols: Sequence[str],
    ) -> None:
        headers = ["SL No.", "File A Row No.", *[sanitize_excel_cell(c) for c in ordered_cols]]
        ws.append(headers)
        _style_header_row(ws, 1, len(headers))
        ws.freeze_panes = "A2"
        ws.print_title_rows = "1:1"

        for sl_no, rec in enumerate(records, start=1):
            row_idx = sl_no + 1
            raw = rec.file_a_original or {}
            row_vals = [
                sl_no,
                rec.file_a_row if rec.file_a_row is not None else "",
                *[sanitize_excel_cell(raw.get(col, "")) for col in ordered_cols],
            ]
            ws.append(row_vals)
            for col_i in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_i)
                cell.font = _MONO_FONT if col_i in (1, 2, 3) else _BODY_FONT
                cell.border = _THIN_BORDER
                cell.fill = _MISSING_FILL if row_idx % 2 == 0 else _ZEBRA_FILL
                if col_i in (1, 2) and isinstance(cell.value, int):
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="right", vertical="center")

        if records:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(records) + 1}"
        _auto_fit_columns(ws)

    def _populate_summary(
        self,
        ws: Worksheet,
        result: ComparisonResult,
        missing_count: int,
    ) -> None:
        ws.merge_cells("A1:B1")
        title_cell = ws["A1"]
        title_cell.value = "EXCELCOMPARE — Missing Records Summary"
        title_cell.fill = _ACCENT_FILL
        title_cell.font = _TITLE_FONT
        title_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[1].height = 30

        id_cols = ", ".join(result.configuration.get("identifier_columns", [])) or "Auto"
        found_in_both = result.summary.matched_records + result.summary.changed_records

        info_rows = [
            ("File A (Main / Master)", result.baseline_filename or "File A"),
            ("File B (Secondary)", result.target_filename or "File B"),
            ("Matching Column", id_cols),
            ("Compared At (UTC)", result.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")),
            ("Total Records in File A", result.summary.total_file_a_records),
            ("Total Records in File B", result.summary.total_file_b_records),
            ("Found in Both Files", found_in_both),
            ("Missing from File B", missing_count),
        ]

        for r_idx, (label, val) in enumerate(info_rows, start=3):
            c_lbl = ws.cell(row=r_idx, column=1, value=label)
            c_lbl.font = _SECTION_FONT
            c_lbl.fill = _SUBHEADER_FILL
            c_lbl.border = _THIN_BORDER

            c_val = ws.cell(row=r_idx, column=2, value=sanitize_excel_cell(val))
            c_val.font = _MONO_FONT if isinstance(val, int) else _BODY_FONT
            c_val.border = _THIN_BORDER
            if isinstance(val, int):
                c_val.number_format = "#,##0"

        _auto_fit_columns(ws, min_width=24, max_width=56)
