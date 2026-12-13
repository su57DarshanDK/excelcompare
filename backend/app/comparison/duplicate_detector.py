"""Duplicate identification key grouping and orthogonal diagnostic flagging."""

from collections import defaultdict
import hashlib
from typing import Dict, List

from app.comparison.key_builder import IndexedSourceRow
from app.schemas.comparison import DuplicateFlags, DuplicateGroupInfo


def make_duplicate_group_id(normalized_key: str) -> str:
    """Create a deterministic, stable identifier for a duplicate key group."""
    digest = hashlib.sha1(normalized_key.encode("utf-8")).hexdigest()[:12]
    return f"dup_{digest}"


def group_occurrences_by_key(
    rows: List[IndexedSourceRow],
) -> Dict[str, List[IndexedSourceRow]]:
    """Index valid rows by canonical normalized key preserving Excel row order."""
    grouped: Dict[str, List[IndexedSourceRow]] = defaultdict(list)
    for row in rows:
        if row.is_valid and row.normalized_key is not None:
            grouped[row.normalized_key].append(row)
    return dict(grouped)


def build_duplicate_flags_for_key(
    normalized_key: str,
    occ_a: List[IndexedSourceRow],
    occ_b: List[IndexedSourceRow],
) -> DuplicateFlags:
    """Compute orthogonal duplicate diagnostic flags for a given key."""
    count_a = len(occ_a)
    count_b = len(occ_b)
    dup_a = count_a > 1
    dup_b = count_b > 1
    is_dup = dup_a or dup_b

    return DuplicateFlags(
        is_duplicate=is_dup,
        is_duplicate_in_file_a=dup_a,
        is_duplicate_in_file_b=dup_b,
        duplicate_group_id=make_duplicate_group_id(normalized_key) if is_dup else None,
        file_a_occurrence_count=count_a,
        file_b_occurrence_count=count_b,
    )


def build_duplicate_group_info(
    normalized_key: str,
    occ_a: List[IndexedSourceRow],
    occ_b: List[IndexedSourceRow],
    *,
    matched_pairs_count: int,
    unmatched_a_count: int,
    unmatched_b_count: int,
) -> DuplicateGroupInfo:
    """Build detailed audit summary for a duplicated identification key."""
    display = (
        occ_a[0].original_key_display
        if occ_a
        else occ_b[0].original_key_display
    )
    rows_a = [r.excel_row_number for r in occ_a]
    rows_b = [r.excel_row_number for r in occ_b]

    parts: List[str] = []
    if len(occ_a) > 1:
        parts.append(
            f"Duplicated in File A ({len(occ_a)} occurrences at rows {', '.join(map(str, rows_a))})"
        )
    elif len(occ_a) == 1:
        parts.append(f"1 occurrence in File A (row {rows_a[0]})")
    else:
        parts.append("0 occurrences in File A")

    if len(occ_b) > 1:
        parts.append(
            f"Duplicated in File B ({len(occ_b)} occurrences at rows {', '.join(map(str, rows_b))})"
        )
    elif len(occ_b) == 1:
        parts.append(f"1 occurrence in File B (row {rows_b[0]})")
    else:
        parts.append("0 occurrences in File B")

    outcome_parts: List[str] = [f"{matched_pairs_count} paired"]
    if unmatched_a_count:
        outcome_parts.append(f"{unmatched_a_count} missing")
    if unmatched_b_count:
        outcome_parts.append(f"{unmatched_b_count} new")

    summary = f"{'; '.join(parts)} -> {', '.join(outcome_parts)}."

    return DuplicateGroupInfo(
        duplicate_group_id=make_duplicate_group_id(normalized_key),
        normalized_key=normalized_key,
        original_key_display=display,
        file_a_count=len(occ_a),
        file_b_count=len(occ_b),
        file_a_rows=rows_a,
        file_b_rows=rows_b,
        matched_pairs_count=matched_pairs_count,
        unmatched_file_a_count=unmatched_a_count,
        unmatched_file_b_count=unmatched_b_count,
        summary=summary,
    )
