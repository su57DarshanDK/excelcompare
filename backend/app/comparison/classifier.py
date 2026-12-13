"""Record classification and audit-trail explanation builder."""

import hashlib
from typing import List

from app.comparison.key_builder import IndexedSourceRow
from app.comparison.matching_engine import (
    MatchedOccurrencePair,
    MatchingOutcome,
    UnmatchedOccurrence,
)
from app.schemas.comparison import (
    ComparisonRecord,
    DuplicateFlags,
    MatchingRelationship,
    RecordClassification,
)


def _make_stable_result_id(
    classification: RecordClassification,
    normalized_key: str | None,
    file_a_row: int | None,
    file_b_row: int | None,
) -> str:
    seed = f"{classification.value}|{normalized_key or 'INVALID'}|{file_a_row or 0}|{file_b_row or 0}"
    return f"res_{hashlib.sha1(seed.encode('utf-8')).hexdigest()[:14]}"


def _duplicate_suffix(flags: DuplicateFlags) -> str:
    if not flags.is_duplicate:
        return ""
    sides: List[str] = []
    if flags.is_duplicate_in_file_a:
        sides.append(f"File A ({flags.file_a_occurrence_count}x)")
    if flags.is_duplicate_in_file_b:
        sides.append(f"File B ({flags.file_b_occurrence_count}x)")
    return f" Key is duplicated in {' and '.join(sides)}."


def _classify_matched_pair(pair: MatchedOccurrencePair) -> ComparisonRecord:
    has_diffs = len(pair.field_differences) > 0
    classification = (
        RecordClassification.CHANGED if has_diffs else RecordClassification.MATCHED
    )
    if has_diffs:
        changed_names = ", ".join(diff.field_name for diff in pair.field_differences)
        reason = (
            f"Identification key matched (File A row {pair.row_a.excel_row_number} "
            f"<-> File B row {pair.row_b.excel_row_number}); "
            f"{len(pair.field_differences)} field(s) changed: {changed_names}."
        )
    else:
        reason = (
            f"Identification key matched (File A row {pair.row_a.excel_row_number} "
            f"<-> File B row {pair.row_b.excel_row_number}); all compared fields unchanged."
        )
    reason += _duplicate_suffix(pair.duplicate_flags)

    return ComparisonRecord(
        result_id=_make_stable_result_id(
            classification,
            pair.row_a.normalized_key,
            pair.row_a.excel_row_number,
            pair.row_b.excel_row_number,
        ),
        classification=classification,
        duplicate_flags=pair.duplicate_flags,
        file_a_sheet=pair.row_a.sheet_name,
        file_b_sheet=pair.row_b.sheet_name,
        file_a_row=pair.row_a.excel_row_number,
        file_b_row=pair.row_b.excel_row_number,
        file_a_original=pair.row_a.raw_cells,
        file_b_original=pair.row_b.raw_cells,
        original_key=pair.row_a.original_key,
        original_key_display=pair.row_a.original_key_display,
        normalized_key=pair.row_a.normalized_key,
        matching_relationship=pair.relationship,
        field_differences=pair.field_differences,
        reason=reason,
    )


def _classify_unmatched_file_a(item: UnmatchedOccurrence) -> ComparisonRecord:
    classification = RecordClassification.MISSING
    if item.duplicate_flags.is_duplicate_in_file_a and item.duplicate_flags.file_b_occurrence_count > 0:
        reason = (
            f"Excess duplicate occurrence in File A (row {item.row.excel_row_number}) "
            f"could not be paired because File B only contains "
            f"{item.duplicate_flags.file_b_occurrence_count} occurrence(s)."
        )
    else:
        reason = (
            f"Present in File A (row {item.row.excel_row_number}) "
            "but absent in File B."
        )
    reason += _duplicate_suffix(item.duplicate_flags)

    return ComparisonRecord(
        result_id=_make_stable_result_id(
            classification,
            item.row.normalized_key,
            item.row.excel_row_number,
            None,
        ),
        classification=classification,
        duplicate_flags=item.duplicate_flags,
        file_a_sheet=item.row.sheet_name,
        file_b_sheet=None,
        file_a_row=item.row.excel_row_number,
        file_b_row=None,
        file_a_original=item.row.raw_cells,
        file_b_original=None,
        original_key=item.row.original_key,
        original_key_display=item.row.original_key_display,
        normalized_key=item.row.normalized_key,
        matching_relationship=item.relationship,
        field_differences=[],
        reason=reason,
    )


def _classify_unmatched_file_b(item: UnmatchedOccurrence) -> ComparisonRecord:
    classification = RecordClassification.NEW
    if item.duplicate_flags.is_duplicate_in_file_b and item.duplicate_flags.file_a_occurrence_count > 0:
        reason = (
            f"Excess duplicate occurrence in File B (row {item.row.excel_row_number}) "
            f"could not be paired because File A only contains "
            f"{item.duplicate_flags.file_a_occurrence_count} occurrence(s)."
        )
    else:
        reason = (
            f"Newly appearing in File B (row {item.row.excel_row_number}); "
            "no matching occurrence in File A."
        )
    reason += _duplicate_suffix(item.duplicate_flags)

    return ComparisonRecord(
        result_id=_make_stable_result_id(
            classification,
            item.row.normalized_key,
            None,
            item.row.excel_row_number,
        ),
        classification=classification,
        duplicate_flags=item.duplicate_flags,
        file_a_sheet=None,
        file_b_sheet=item.row.sheet_name,
        file_a_row=None,
        file_b_row=item.row.excel_row_number,
        file_a_original=None,
        file_b_original=item.row.raw_cells,
        original_key=item.row.original_key,
        original_key_display=item.row.original_key_display,
        normalized_key=item.row.normalized_key,
        matching_relationship=item.relationship,
        field_differences=[],
        reason=reason,
    )


def _classify_invalid_row(row: IndexedSourceRow) -> ComparisonRecord:
    is_file_a = row.side == "file_a"
    return ComparisonRecord(
        result_id=_make_stable_result_id(
            RecordClassification.INVALID,
            None,
            row.excel_row_number if is_file_a else None,
            row.excel_row_number if not is_file_a else None,
        ),
        classification=RecordClassification.INVALID,
        duplicate_flags=DuplicateFlags(),
        file_a_sheet=row.sheet_name if is_file_a else None,
        file_b_sheet=row.sheet_name if not is_file_a else None,
        file_a_row=row.excel_row_number if is_file_a else None,
        file_b_row=row.excel_row_number if not is_file_a else None,
        file_a_original=row.raw_cells if is_file_a else None,
        file_b_original=row.raw_cells if not is_file_a else None,
        original_key=row.original_key,
        original_key_display=row.original_key_display,
        normalized_key=None,
        matching_relationship=MatchingRelationship.INVALID_KEY,
        field_differences=[],
        reason=(
            f"{'File A' if is_file_a else 'File B'} row {row.excel_row_number}: "
            f"{row.invalid_reason or 'Invalid identification key.'}"
        ),
    )


def classify_all_records(
    outcome: MatchingOutcome,
    invalid_a: List[IndexedSourceRow],
    invalid_b: List[IndexedSourceRow],
) -> List[ComparisonRecord]:
    """Produce ordered, deterministic ComparisonRecord list across all categories."""
    records: List[ComparisonRecord] = []

    for pair in outcome.matched_pairs:
        records.append(_classify_matched_pair(pair))
    for item in outcome.unmatched_file_a:
        records.append(_classify_unmatched_file_a(item))
    for item in outcome.unmatched_file_b:
        records.append(_classify_unmatched_file_b(item))
    for inv in invalid_a:
        records.append(_classify_invalid_row(inv))
    for inv in invalid_b:
        records.append(_classify_invalid_row(inv))

    # Deterministic display priority: CHANGED -> MISSING -> NEW -> INVALID -> MATCHED,
    # ordered by source row number within each group.
    priority = {
        RecordClassification.CHANGED: 0,
        RecordClassification.MISSING: 1,
        RecordClassification.NEW: 2,
        RecordClassification.INVALID: 3,
        RecordClassification.MATCHED: 4,
    }
    records.sort(
        key=lambda rec: (
            priority[rec.classification],
            rec.file_a_row if rec.file_a_row is not None else 10**9,
            rec.file_b_row if rec.file_b_row is not None else 10**9,
            rec.result_id,
        )
    )
    return records
