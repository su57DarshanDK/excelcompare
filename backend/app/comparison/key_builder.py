"""Deterministic single-column and composite-key extraction and validation."""

from dataclasses import dataclass
import json
from typing import Dict, List, Optional, Tuple

from app.comparison.normalization import (
    normalize_identifier_component,
    normalize_unicode_text,
)
from app.schemas.workspace import PreviewRow


@dataclass(frozen=True)
class IndexedSourceRow:
    """Represents a single row from File A or File B with extracted key metadata."""

    side: str  # "file_a" or "file_b"
    sheet_name: str
    excel_row_number: int
    raw_cells: Dict[str, str]
    original_key: Dict[str, str]
    original_key_display: str
    normalized_key: Optional[str]
    is_valid: bool
    invalid_reason: Optional[str]


def extract_row_key(
    row: PreviewRow,
    *,
    side: str,
    sheet_name: str,
    id_columns_for_side: List[Tuple[str, str]],
    trim_whitespace: bool,
    case_sensitive_ids: bool,
) -> IndexedSourceRow:
    """Build deterministic single or composite identification key for a row.

    Args:
        id_columns_for_side: List of (canonical_source_col_name, side_actual_col_name).
    """
    original_key: Dict[str, str] = {}
    display_parts: List[str] = []
    normalized_parts: List[str] = []
    invalid_columns: List[str] = []

    for canonical_name, actual_col in id_columns_for_side:
        raw_val = normalize_unicode_text(row.cells.get(actual_col, ""))
        original_key[canonical_name] = raw_val
        display_parts.append(raw_val.strip() if raw_val.strip() else "<blank>")

        norm_val, is_ok, _err = normalize_identifier_component(
            raw_val,
            trim_whitespace=trim_whitespace,
            case_sensitive=case_sensitive_ids,
        )
        if not is_ok:
            invalid_columns.append(canonical_name)
        else:
            normalized_parts.append(norm_val)

    original_display = " | ".join(display_parts)

    if invalid_columns:
        cols_str = ", ".join(invalid_columns)
        return IndexedSourceRow(
            side=side,
            sheet_name=sheet_name,
            excel_row_number=row.row_number,
            raw_cells=row.cells,
            original_key=original_key,
            original_key_display=original_display,
            normalized_key=None,
            is_valid=False,
            invalid_reason=f"Missing or blank identification value in column(s): {cols_str}.",
        )

    # Canonical JSON tuple encoding avoids delimiter collisions in composite keys
    canonical_key = json.dumps(normalized_parts, ensure_ascii=False)
    return IndexedSourceRow(
        side=side,
        sheet_name=sheet_name,
        excel_row_number=row.row_number,
        raw_cells=row.cells,
        original_key=original_key,
        original_key_display=original_display,
        normalized_key=canonical_key,
        is_valid=True,
        invalid_reason=None,
    )
