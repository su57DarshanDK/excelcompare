"""Reusable Excel workbook inspection, safe cell extraction, and preview service."""

from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
from html.parser import HTMLParser
import logging
import math
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException
import xlrd

from app.core.exceptions import WorkbookProcessingError
from app.core.security import HTML_TABLE_XLS_FORMAT, decode_text_with_bom
from app.schemas.workspace import (
    HeaderColumnInfo,
    MappingSuggestion,
    MappingSuggestionsResponse,
    PreviewRow,
    WorksheetSummary,
)

logger = logging.getLogger(__name__)

_ZERO_PAD_FORMAT_RE = re.compile(r"^0+$")
_NORMALIZE_HEADER_RE = re.compile(r"[^a-z0-9]+")
_MAX_HEADER_SCAN_ROWS = 25


@dataclass
class _ExtractedSheetData:
    summary: WorksheetSummary
    rows: List[PreviewRow]


def normalize_header_text(value: str) -> str:
    """Normalize header names for comparison and mapping suggestions."""
    return _NORMALIZE_HEADER_RE.sub(" ", value.strip().lower()).strip()


def format_excel_cell(raw_value: Any, number_format: Optional[str] = None) -> str:
    """Convert raw Excel cell values to strings without losing leading zeros.

    Identifiers such as RC numbers, employee IDs, or padded codes stored as text
    or zero-padded integer formats preserve their exact leading-zero representation.
    """
    if raw_value is None:
        return ""

    if isinstance(raw_value, bool):
        return "TRUE" if raw_value else "FALSE"

    if isinstance(raw_value, str):
        return raw_value.strip() if raw_value.strip() == "" else raw_value

    if isinstance(raw_value, (datetime, date, dt_time)):
        return raw_value.isoformat()

    if isinstance(raw_value, int):
        fmt = (number_format or "").strip()
        if _ZERO_PAD_FORMAT_RE.match(fmt) and raw_value >= 0:
            return str(raw_value).zfill(len(fmt))
        return str(raw_value)

    if isinstance(raw_value, float):
        if math.isnan(raw_value) or math.isinf(raw_value):
            return ""
        fmt = (number_format or "").strip()
        if raw_value.is_integer():
            int_val = int(raw_value)
            if _ZERO_PAD_FORMAT_RE.match(fmt) and int_val >= 0:
                return str(int_val).zfill(len(fmt))
            return str(int_val)
        return str(raw_value)

    return str(raw_value)


def _detect_header_row_index(
    raw_rows: Sequence[Sequence[str]],
    merged_horizontal_spans: Sequence[Tuple[int, int, int]],
) -> Optional[int]:
    """Identify the most likely 0-based header row within the top scan window.

    Handles leading blank rows and single-cell merged title banners above the real
    column header row.
    """
    limit = min(len(raw_rows), _MAX_HEADER_SCAN_ROWS)
    non_empty_indices: List[Tuple[int, int]] = []

    for idx in range(limit):
        populated = sum(1 for cell in raw_rows[idx] if cell.strip() != "")
        if populated > 0:
            non_empty_indices.append((idx, populated))

    if not non_empty_indices:
        return None

    first_idx, first_count = non_empty_indices[0]
    first_is_banner_merge = any(
        r == first_idx and (c_end - c_start) >= 1 for (r, c_start, c_end) in merged_horizontal_spans
    )

    # If the first populated row has a single value (banner/title) and a nearby
    # row below has multiple column headers, treat that multi-column row as header.
    if first_count == 1 or first_is_banner_merge:
        for next_idx, next_count in non_empty_indices[1:4]:
            if next_count >= 2 and (next_idx - first_idx) <= 3:
                return next_idx

    return first_idx


def _build_columns_and_rows(
    raw_rows: List[List[str]],
    sheet_name: str,
    merged_horizontal_spans: Sequence[Tuple[int, int, int]],
) -> _ExtractedSheetData:
    """Build normalized HeaderColumnInfo metadata and populated PreviewRow records."""
    warnings: List[str] = []
    header_idx = _detect_header_row_index(raw_rows, merged_horizontal_spans)

    if header_idx is None:
        warnings.append("Worksheet is empty and contains no headers or records.")
        summary = WorksheetSummary(
            name=sheet_name,
            row_count=0,
            column_count=0,
            header_row_number=None,
            headers=[],
            is_empty=True,
            warnings=warnings,
        )
        return _ExtractedSheetData(summary=summary, rows=[])

    has_merged_headers = any(
        r == header_idx for (r, _cs, _ce) in merged_horizontal_spans
    )
    if has_merged_headers:
        warnings.append(
            "Merged header cells were detected and flattened carefully; verify column names."
        )

    header_row = raw_rows[header_idx]
    data_slice = raw_rows[header_idx + 1 :]

    # Determine active rightmost populated column across header and data rows
    max_col = 0
    for col_i, val in enumerate(header_row):
        if val.strip() != "":
            max_col = max(max_col, col_i + 1)
    for row in data_slice:
        for col_i, val in enumerate(row):
            if val.strip() != "":
                max_col = max(max_col, col_i + 1)

    if max_col == 0:
        warnings.append("Worksheet contains no populated columns.")
        summary = WorksheetSummary(
            name=sheet_name,
            row_count=0,
            column_count=0,
            header_row_number=header_idx + 1,
            headers=[],
            is_empty=True,
            warnings=warnings,
        )
        return _ExtractedSheetData(summary=summary, rows=[])

    # Extract raw header labels across [0..max_col)
    raw_labels: List[Tuple[str, bool]] = []
    missing_header_count = 0
    for col_i in range(max_col):
        cell_val = header_row[col_i].strip() if col_i < len(header_row) else ""
        if cell_val == "":
            missing_header_count += 1
            raw_labels.append((f"Unnamed_Col_{col_i + 1}", True))
        else:
            raw_labels.append((cell_val, False))

    if missing_header_count > 0:
        warnings.append(
            f"{missing_header_count} missing (blank) column header(s) detected."
        )

    # Track duplicate header names cleanly without overwriting keys
    name_totals: Dict[str, int] = {}
    for label, is_missing in raw_labels:
        if not is_missing:
            name_totals[label] = name_totals.get(label, 0) + 1

    duplicate_names = sorted(name for name, count in name_totals.items() if count > 1)
    if duplicate_names:
        warnings.append(
            f"Duplicate column header(s) detected: {', '.join(duplicate_names)}."
        )

    seen_counts: Dict[str, int] = {}
    columns: List[HeaderColumnInfo] = []
    for col_i, (label, is_missing) in enumerate(raw_labels):
        count = seen_counts.get(label, 0) + 1
        seen_counts[label] = count
        is_duplicate = not is_missing and name_totals.get(label, 0) > 1
        key = label if count == 1 else f"{label} ({count})"

        columns.append(
            HeaderColumnInfo(
                key=key,
                name=label,
                normalized_name=normalize_header_text(label),
                index=col_i,
                is_duplicate=is_duplicate,
                is_missing_header=is_missing,
            )
        )

    # Extract populated data rows (skip completely blank rows, keep real Excel row numbers)
    populated_rows: List[PreviewRow] = []
    for offset, row in enumerate(data_slice):
        excel_row_num = header_idx + 2 + offset
        cells: Dict[str, str] = {}
        empty_fields: List[str] = []
        has_any_value = False

        for col in columns:
            val = row[col.index] if col.index < len(row) else ""
            if val.strip() != "":
                has_any_value = True
            else:
                empty_fields.append(col.key)
            cells[col.key] = val

        if has_any_value:
            populated_rows.append(
                PreviewRow(
                    row_number=excel_row_num,
                    cells=cells,
                    empty_fields=empty_fields,
                )
            )

    is_empty = len(populated_rows) == 0
    if is_empty:
        warnings.append("Worksheet contains headers but no populated data records.")

    summary = WorksheetSummary(
        name=sheet_name,
        row_count=len(populated_rows),
        column_count=len(columns),
        header_row_number=header_idx + 1,
        headers=columns,
        is_empty=is_empty,
        has_missing_headers=missing_header_count > 0,
        has_duplicate_headers=len(duplicate_names) > 0,
        duplicate_header_names=duplicate_names,
        has_merged_headers=has_merged_headers,
        warnings=warnings,
    )
    return _ExtractedSheetData(summary=summary, rows=populated_rows)


class WorkbookService:
    """Reads, validates, and previews .xlsx and .xls workbooks without modifying sources."""

    def inspect_workbook(self, file_path: Path, extension: str) -> List[WorksheetSummary]:
        """Inspect all worksheets in a staged Excel workbook."""
        ext = extension.lower()
        if ext == ".xlsx":
            return self._inspect_xlsx(file_path)
        if ext == ".xls":
            return self._inspect_xls(file_path)
        if ext == HTML_TABLE_XLS_FORMAT:
            return self._inspect_html_xls(file_path)
        raise WorkbookProcessingError(
            message=f"Unsupported workbook format '{extension}'.",
            code="UNSUPPORTED_FILE_TYPE",
        )

    def read_sheet_rows(
        self,
        file_path: Path,
        extension: str,
        sheet_name: Optional[str] = None,
    ) -> Tuple[WorksheetSummary, List[PreviewRow]]:
        """Read all populated rows of a worksheet in a single pass for comparison."""
        ext = extension.lower()
        if ext == ".xlsx":
            extracted = self._read_xlsx_sheet(file_path, sheet_name)
        elif ext == ".xls":
            extracted = self._read_xls_sheet(file_path, sheet_name)
        elif ext == HTML_TABLE_XLS_FORMAT:
            extracted = self._read_html_xls_sheet(file_path, sheet_name)
        else:
            raise WorkbookProcessingError(
                message=f"Unsupported workbook format '{extension}'.",
                code="UNSUPPORTED_FILE_TYPE",
            )
        return extracted.summary, extracted.rows

    def get_sheet_preview(
        self,
        file_path: Path,
        extension: str,
        sheet_name: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
        search: str = "",
    ) -> Tuple[WorksheetSummary, List[PreviewRow], int, int]:
        """Return paginated rows from the actual worksheet without loading all rows to UI."""
        ext = extension.lower()
        if ext == ".xlsx":
            extracted = self._read_xlsx_sheet(file_path, sheet_name)
        elif ext == ".xls":
            extracted = self._read_xls_sheet(file_path, sheet_name)
        elif ext == HTML_TABLE_XLS_FORMAT:
            extracted = self._read_html_xls_sheet(file_path, sheet_name)
        else:
            raise WorkbookProcessingError(
                message=f"Unsupported workbook format '{extension}'.",
                code="UNSUPPORTED_FILE_TYPE",
            )

        rows = extracted.rows
        total_records = len(rows)

        search_term = search.strip().lower()
        if search_term:
            rows = [
                row
                for row in rows
                if any(search_term in cell.lower() for cell in row.cells.values())
            ]

        filtered_records = len(rows)
        start = (page - 1) * page_size
        end = start + page_size
        paged_rows = rows[start:end]

        return extracted.summary, paged_rows, total_records, filtered_records

    def suggest_column_mappings(
        self,
        workspace_id: str,
        sheet_a_summary: WorksheetSummary,
        sheet_b_summary: WorksheetSummary,
    ) -> MappingSuggestionsResponse:
        """Suggest column pairings using normalized header similarity.

        Ambiguous or fuzzy matches are always flagged with requires_confirmation=True
        and are never silently finalized without user review.
        """
        headers_a = sheet_a_summary.headers
        headers_b = sheet_b_summary.headers

        norm_b_map: Dict[str, List[HeaderColumnInfo]] = {}
        for col_b in headers_b:
            norm_b_map.setdefault(col_b.normalized_name, []).append(col_b)

        suggestions: List[MappingSuggestion] = []
        matched_a: set[str] = set()
        matched_b: set[str] = set()

        # Pass 1: Exact normalized 1-to-1 header matches
        for col_a in headers_a:
            if not col_a.normalized_name:
                continue
            candidates = norm_b_map.get(col_a.normalized_name, [])
            if len(candidates) == 1 and candidates[0].key not in matched_b:
                target = candidates[0]
                exact_same = col_a.name.strip().lower() == target.name.strip().lower()
                suggestions.append(
                    MappingSuggestion(
                        source_column=col_a.key,
                        target_column=target.key,
                        confidence="exact_normalized",
                        requires_confirmation=not exact_same,
                        reason=(
                            "Exact header match"
                            if exact_same
                            else "Normalized header match (punctuation/case normalized)"
                        ),
                    )
                )
                matched_a.add(col_a.key)
                matched_b.add(target.key)

        # Pass 2: Token overlap / partial similarity (always flagged for confirmation)
        for col_a in headers_a:
            if col_a.key in matched_a or not col_a.normalized_name:
                continue
            tokens_a = set(col_a.normalized_name.split())
            best_score = 0.0
            best_targets: List[HeaderColumnInfo] = []

            for col_b in headers_b:
                if col_b.key in matched_b or not col_b.normalized_name:
                    continue
                tokens_b = set(col_b.normalized_name.split())
                if not tokens_a or not tokens_b:
                    continue

                intersection = tokens_a & tokens_b
                union = tokens_a | tokens_b
                jaccard = len(intersection) / len(union)
                substring_bonus = (
                    0.25
                    if (
                        col_a.normalized_name in col_b.normalized_name
                        or col_b.normalized_name in col_a.normalized_name
                    )
                    else 0.0
                )
                score = jaccard + substring_bonus

                if score >= 0.33:
                    if score > best_score:
                        best_score = score
                        best_targets = [col_b]
                    elif abs(score - best_score) < 1e-6:
                        best_targets.append(col_b)

            for target in best_targets[:2]:
                is_multi = len(best_targets) > 1
                suggestions.append(
                    MappingSuggestion(
                        source_column=col_a.key,
                        target_column=target.key,
                        confidence="ambiguous" if is_multi else "token_similarity",
                        requires_confirmation=True,
                        reason=(
                            "Multiple possible target headers found — manual confirmation required"
                            if is_multi
                            else "Partial header similarity — verify before confirming"
                        ),
                    )
                )

        unmapped_source = [c.key for c in headers_a if c.key not in matched_a]
        unmapped_target = [c.key for c in headers_b if c.key not in matched_b]

        return MappingSuggestionsResponse(
            workspace_id=workspace_id,
            sheet_a=sheet_a_summary.name,
            sheet_b=sheet_b_summary.name,
            suggestions=suggestions,
            unmapped_source_columns=unmapped_source,
            unmapped_target_columns=unmapped_target,
        )

    def _inspect_xlsx(self, file_path: Path) -> List[WorksheetSummary]:
        wb = self._open_xlsx(file_path)
        try:
            summaries: List[WorksheetSummary] = []
            for sheet_name in wb.sheetnames:
                extracted = self._extract_xlsx_sheet(wb[sheet_name], sheet_name)
                summaries.append(extracted.summary)
            return summaries
        finally:
            wb.close()

    def _read_xlsx_sheet(
        self, file_path: Path, sheet_name: Optional[str]
    ) -> _ExtractedSheetData:
        wb = self._open_xlsx(file_path)
        try:
            if not wb.sheetnames:
                raise WorkbookProcessingError(
                    message="Workbook contains no worksheets.",
                    code="WORKBOOK_EMPTY",
                )
            resolved_name = sheet_name or wb.sheetnames[0]
            if resolved_name not in wb.sheetnames:
                raise WorkbookProcessingError(
                    message=f"Worksheet '{resolved_name}' was not found in workbook.",
                    code="WORKSHEET_NOT_FOUND",
                    status_code=404,
                )
            return self._extract_xlsx_sheet(wb[resolved_name], resolved_name)
        finally:
            wb.close()

    def _open_xlsx(self, file_path: Path) -> openpyxl.Workbook:
        try:
            # data_only=True reads cached formula values without executing formulas/macros.
            return openpyxl.load_workbook(
                filename=file_path,
                read_only=False,
                data_only=True,
                keep_vba=False,
            )
        except (InvalidFileException, BadZipFile, KeyError, OSError, ValueError) as exc:
            msg = str(exc).lower()
            if "encrypt" in msg or "password" in msg:
                raise WorkbookProcessingError(
                    message="Workbook is password-protected. Please remove encryption before uploading.",
                    code="WORKBOOK_PASSWORD_PROTECTED",
                ) from exc
            logger.warning("Failed to open .xlsx workbook: %s", exc)
            raise WorkbookProcessingError(
                message="Unable to read .xlsx workbook. The file may be corrupted or malformed.",
                code="WORKBOOK_CORRUPTED",
            ) from exc

    def _extract_xlsx_sheet(self, ws: Any, sheet_name: str) -> _ExtractedSheetData:
        merged_horizontal_spans: List[Tuple[int, int, int]] = []
        merged_lookup: Dict[Tuple[int, int], str] = {}

        for m_range in getattr(ws.merged_cells, "ranges", []):
            min_r = m_range.min_row - 1
            max_r = m_range.max_row - 1
            min_c = m_range.min_col - 1
            max_c = m_range.max_col - 1
            if min_c != max_c:
                merged_horizontal_spans.append((min_r, min_c, max_c))
            top_left_cell = ws.cell(row=m_range.min_row, column=m_range.min_col)
            top_left_text = format_excel_cell(
                top_left_cell.value, getattr(top_left_cell, "number_format", None)
            )
            # Only propagate merged values across header candidate rows to preserve
            # header clarity without fabricating values into data rows.
            if min_r < _MAX_HEADER_SCAN_ROWS and min_r == max_r:
                for col_idx in range(min_c, max_c + 1):
                    merged_lookup[(min_r, col_idx)] = top_left_text

        raw_rows: List[List[str]] = []
        for r_idx, row_cells in enumerate(ws.iter_rows(values_only=False)):
            formatted_row: List[str] = []
            for c_idx, cell in enumerate(row_cells):
                val_str = format_excel_cell(
                    cell.value, getattr(cell, "number_format", None)
                )
                if val_str == "" and (r_idx, c_idx) in merged_lookup:
                    val_str = merged_lookup[(r_idx, c_idx)]
                formatted_row.append(val_str)
            raw_rows.append(formatted_row)

        return _build_columns_and_rows(raw_rows, sheet_name, merged_horizontal_spans)

    def _inspect_xls(self, file_path: Path) -> List[WorksheetSummary]:
        wb = self._open_xls(file_path)
        try:
            summaries: List[WorksheetSummary] = []
            for sheet_name in wb.sheet_names():
                sheet = wb.sheet_by_name(sheet_name)
                extracted = self._extract_xls_sheet(wb, sheet, sheet_name)
                summaries.append(extracted.summary)
            return summaries
        finally:
            wb.release_resources()

    def _read_xls_sheet(
        self, file_path: Path, sheet_name: Optional[str]
    ) -> _ExtractedSheetData:
        wb = self._open_xls(file_path)
        try:
            names = wb.sheet_names()
            if not names:
                raise WorkbookProcessingError(
                    message="Workbook contains no worksheets.",
                    code="WORKBOOK_EMPTY",
                )
            resolved_name = sheet_name or names[0]
            if resolved_name not in names:
                raise WorkbookProcessingError(
                    message=f"Worksheet '{resolved_name}' was not found in workbook.",
                    code="WORKSHEET_NOT_FOUND",
                    status_code=404,
                )
            sheet = wb.sheet_by_name(resolved_name)
            return self._extract_xls_sheet(wb, sheet, resolved_name)
        finally:
            wb.release_resources()

    def _open_xls(self, file_path: Path) -> xlrd.Book:
        try:
            return xlrd.open_workbook(
                str(file_path), on_demand=True, formatting_info=False
            )
        except xlrd.biffh.XLRDError as exc:
            msg = str(exc).lower()
            if "encrypt" in msg or "password" in msg:
                raise WorkbookProcessingError(
                    message="Legacy .xls workbook is password-protected. Please remove encryption before uploading.",
                    code="WORKBOOK_PASSWORD_PROTECTED",
                ) from exc
            if "can't find workbook" in msg or "not a biff" in msg or "unsupported format" in msg:
                raise WorkbookProcessingError(
                    message="The uploaded OLE2 file does not contain a valid Excel (.xls) workbook.",
                    code="UNSUPPORTED_WORKBOOK_FORMAT",
                ) from exc
            logger.warning("Failed to open .xls workbook: %s", exc)
            raise WorkbookProcessingError(
                message="Unable to read .xls workbook. The file may be corrupted or malformed.",
                code="WORKBOOK_CORRUPTED",
            ) from exc
        except (OSError, ValueError) as exc:
            logger.warning("Unexpected error reading .xls workbook: %s", exc)
            raise WorkbookProcessingError(
                message="Unable to read .xls workbook. The file may be corrupted.",
                code="WORKBOOK_CORRUPTED",
            ) from exc

    def _extract_xls_sheet(
        self, wb: xlrd.Book, sheet: xlrd.sheet.Sheet, sheet_name: str
    ) -> _ExtractedSheetData:
        merged_horizontal_spans: List[Tuple[int, int, int]] = []
        for rlo, rhi, clo, chi in getattr(sheet, "merged_cells", []):
            if chi - clo > 1 and rhi - rlo == 1:
                merged_horizontal_spans.append((rlo, clo, chi - 1))

        raw_rows: List[List[str]] = []
        for r_idx in range(sheet.nrows):
            row_values: List[str] = []
            for c_idx in range(sheet.ncols):
                cell = sheet.cell(r_idx, c_idx)
                row_values.append(self._format_xlrd_cell(wb, cell))
            raw_rows.append(row_values)

        return _build_columns_and_rows(raw_rows, sheet_name, merged_horizontal_spans)

    def _format_xlrd_cell(self, wb: xlrd.Book, cell: xlrd.sheet.Cell) -> str:
        if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
            return ""
        if cell.ctype == xlrd.XL_CELL_TEXT:
            return format_excel_cell(str(cell.value))
        if cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return "TRUE" if cell.value else "FALSE"
        if cell.ctype == xlrd.XL_CELL_DATE:
            try:
                dt = xlrd.xldate_as_datetime(cell.value, wb.datemode)
                return dt.isoformat()
            except Exception:
                return str(cell.value)
        if cell.ctype == xlrd.XL_CELL_ERROR:
            return ""
        return format_excel_cell(cell.value)

    def _inspect_html_xls(self, file_path: Path) -> List[WorksheetSummary]:
        tables = self._parse_html_tables(file_path)
        return [extracted.summary for _name, extracted in tables]

    def _read_html_xls_sheet(
        self, file_path: Path, sheet_name: Optional[str]
    ) -> _ExtractedSheetData:
        tables = self._parse_html_tables(file_path)
        if not tables:
            raise WorkbookProcessingError(
                message="HTML-based Excel export contains no readable tables.",
                code="WORKBOOK_EMPTY",
            )
        if sheet_name is None:
            return tables[0][1]
        for name, extracted in tables:
            if name == sheet_name:
                return extracted
        raise WorkbookProcessingError(
            message=f"Worksheet '{sheet_name}' was not found in workbook.",
            code="WORKSHEET_NOT_FOUND",
            status_code=404,
        )

    def _parse_html_tables(
        self, file_path: Path
    ) -> List[Tuple[str, _ExtractedSheetData]]:
        raw_bytes = file_path.read_bytes()
        decoded = decode_text_with_bom(raw_bytes)
        if decoded is None:
            raise WorkbookProcessingError(
                message="Unable to decode HTML-based Excel export text encoding.",
                code="WORKBOOK_CORRUPTED",
            )

        text, _encoding = decoded
        parser = _HtmlExcelTableParser()
        try:
            parser.feed(text)
            parser.close()
        except Exception as exc:
            logger.warning("Failed to parse HTML Excel export: %s", exc)
            raise WorkbookProcessingError(
                message="Unable to parse HTML-based Excel table structure.",
                code="WORKBOOK_CORRUPTED",
            ) from exc

        results: List[Tuple[str, _ExtractedSheetData]] = []
        used_names: Dict[str, int] = {}
        for idx, tbl in enumerate(parser.tables, start=1):
            raw_name = re.sub(r"\s+", " ", tbl.caption).strip()
            base_name = (raw_name[:31].strip() if raw_name else f"Sheet{idx}") or f"Sheet{idx}"
            count = used_names.get(base_name, 0) + 1
            used_names[base_name] = count
            sheet_name = base_name if count == 1 else f"{base_name[:26]} ({count})"
            extracted = _build_columns_and_rows(
                tbl.rows, sheet_name, tbl.merged_horizontal_spans
            )
            results.append((sheet_name, extracted))
        return results


@dataclass
class _ParsedHtmlTable:
    caption: str
    rows: List[List[str]]
    merged_horizontal_spans: List[Tuple[int, int, int]]


class _HtmlExcelTableParser(HTMLParser):
    """Dedicated read-only HTML-table Excel parser that strips scripts and preserves strings."""

    _SKIP_TAGS = frozenset({"script", "style", "iframe", "object", "embed", "noscript"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: List[_ParsedHtmlTable] = []
        self._skip_depth = 0
        self._table_depth = 0
        self._in_caption = False
        self._in_row = False
        self._in_cell = False

        self._caption_parts: List[str] = []
        self._current_rows: List[List[str]] = []
        self._current_spans: List[Tuple[int, int, int]] = []
        self._current_row: List[str] = []
        self._cell_parts: List[str] = []
        self._cell_colspan = 1

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if t == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._caption_parts = []
                self._current_rows = []
                self._current_spans = []
            return

        if self._table_depth != 1:
            if self._in_cell and t == "br":
                self._cell_parts.append(" ")
            return

        if t == "caption":
            self._in_caption = True
        elif t == "tr":
            self._in_row = True
            self._current_row = []
        elif t in ("th", "td") and self._in_row:
            self._in_cell = True
            self._cell_parts = []
            self._cell_colspan = 1
            for k, v in attrs:
                if k.lower() == "colspan" and v and v.isdigit():
                    self._cell_colspan = max(1, min(64, int(v)))
        elif t == "br" and self._in_cell:
            self._cell_parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if t == "table" and self._table_depth > 0:
            if self._table_depth == 1 and self._current_rows:
                self.tables.append(
                    _ParsedHtmlTable(
                        caption="".join(self._caption_parts),
                        rows=self._current_rows,
                        merged_horizontal_spans=self._current_spans,
                    )
                )
            self._table_depth -= 1
            return

        if self._table_depth != 1:
            return

        if t == "caption":
            self._in_caption = False
        elif t in ("th", "td") and self._in_cell:
            cell_text = "".join(self._cell_parts).replace("\xa0", " ").strip()
            col_start = len(self._current_row)
            self._current_row.append(cell_text)
            if self._cell_colspan > 1:
                row_idx = len(self._current_rows)
                self._current_spans.append(
                    (row_idx, col_start, col_start + self._cell_colspan - 1)
                )
                for _ in range(self._cell_colspan - 1):
                    self._current_row.append(cell_text if row_idx < _MAX_HEADER_SCAN_ROWS else "")
            self._in_cell = False
        elif t == "tr" and self._in_row:
            self._current_rows.append(self._current_row)
            self._in_row = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_caption and self._table_depth == 1:
            self._caption_parts.append(data)
        elif self._in_cell and self._table_depth == 1:
            self._cell_parts.append(data)
