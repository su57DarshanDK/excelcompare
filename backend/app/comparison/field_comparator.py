"""Field-level comparison and closeness scoring for matched record pairs."""

from typing import List, Tuple

from app.comparison.key_builder import IndexedSourceRow
from app.comparison.normalization import normalize_field_value, normalize_unicode_text
from app.schemas.comparison import FieldComparisonRules, FieldDifference


def compare_record_fields(
    row_a: IndexedSourceRow,
    row_b: IndexedSourceRow,
    *,
    compared_field_pairs: List[Tuple[str, str]],
    rules: FieldComparisonRules,
) -> Tuple[List[FieldDifference], int]:
    """Compare configured fields between a paired File A row and File B row.

    Returns:
        (differences, raw_exact_matches):
        - differences: structured list of FieldDifference items
        - raw_exact_matches: count of fields whose raw Unicode values match verbatim
          (used as a deterministic tie-breaker during duplicate-group pairing).
    """
    differences: List[FieldDifference] = []
    raw_exact_matches = 0

    for source_col, target_col in compared_field_pairs:
        raw_a = normalize_unicode_text(row_a.raw_cells.get(source_col, ""))
        raw_b = normalize_unicode_text(row_b.raw_cells.get(target_col, ""))

        if raw_a == raw_b:
            raw_exact_matches += 1
            continue

        norm_a, rules_a = normalize_field_value(raw_a, rules)
        norm_b, rules_b = normalize_field_value(raw_b, rules)

        if norm_a != norm_b:
            applied = sorted(set(rules_a) | set(rules_b))
            differences.append(
                FieldDifference(
                    field_name=source_col,
                    target_field_name=target_col,
                    previous_value=raw_a,
                    current_value=raw_b,
                    file_a_row=row_a.excel_row_number,
                    file_b_row=row_b.excel_row_number,
                    applied_rules=applied,
                )
            )

    return differences, raw_exact_matches
