"""Occurrence-aware deterministic multiset matching engine."""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from app.comparison.duplicate_detector import (
    build_duplicate_flags_for_key,
    build_duplicate_group_info,
)
from app.comparison.field_comparator import compare_record_fields
from app.comparison.key_builder import IndexedSourceRow
from app.schemas.comparison import (
    DuplicateFlags,
    DuplicateGroupInfo,
    FieldComparisonRules,
    FieldDifference,
    MatchingRelationship,
)

# Guardrail preventing quadratic blowup on extreme pathological duplicate buckets
MAX_SIMILARITY_MATRIX_CELLS = 2500

PAIRING_STRATEGY_DESCRIPTION = (
    "Deterministic occurrence-aware multiset matching: 1-to-1 keys pair directly; "
    "duplicate groups (1-to-many, many-to-1, many-to-many) pair greedily by fewest "
    "compared-field differences, then highest raw exact matches, then ascending Excel "
    "source row numbers (falls back to row-order pairing above 2,500 candidate pairs)."
)


@dataclass(frozen=True)
class MatchedOccurrencePair:
    """A paired File A and File B occurrence with field-level comparison output."""

    row_a: IndexedSourceRow
    row_b: IndexedSourceRow
    relationship: MatchingRelationship
    duplicate_flags: DuplicateFlags
    field_differences: List[FieldDifference]


@dataclass(frozen=True)
class UnmatchedOccurrence:
    """An unpaired File A (missing) or File B (new) occurrence."""

    row: IndexedSourceRow
    relationship: MatchingRelationship
    duplicate_flags: DuplicateFlags


@dataclass
class MatchingOutcome:
    """Complete deterministic pairing output across all valid keys."""

    matched_pairs: List[MatchedOccurrencePair]
    unmatched_file_a: List[UnmatchedOccurrence]
    unmatched_file_b: List[UnmatchedOccurrence]
    duplicate_groups: List[DuplicateGroupInfo]
    fallback_group_count: int = 0


def _determine_relationship(count_a: int, count_b: int) -> MatchingRelationship:
    if count_a == 1 and count_b == 1:
        return MatchingRelationship.ONE_TO_ONE
    if count_a == 1 and count_b > 1:
        return MatchingRelationship.ONE_TO_MANY
    if count_a > 1 and count_b == 1:
        return MatchingRelationship.MANY_TO_ONE
    return MatchingRelationship.MANY_TO_MANY


def execute_multiset_matching(
    grouped_a: Dict[str, List[IndexedSourceRow]],
    grouped_b: Dict[str, List[IndexedSourceRow]],
    *,
    compared_field_pairs: List[Tuple[str, str]],
    field_rules: FieldComparisonRules,
) -> MatchingOutcome:
    """Match occurrences deterministically across File A and File B key buckets."""
    matched_pairs: List[MatchedOccurrencePair] = []
    unmatched_file_a: List[UnmatchedOccurrence] = []
    unmatched_file_b: List[UnmatchedOccurrence] = []
    duplicate_groups: List[DuplicateGroupInfo] = []
    fallback_group_count = 0

    # Deterministic key order: File A appearance order followed by File B-only keys
    ordered_keys = list(grouped_a.keys()) + [
        k for k in grouped_b.keys() if k not in grouped_a
    ]

    for key in ordered_keys:
        occ_a = grouped_a.get(key, [])
        occ_b = grouped_b.get(key, [])
        count_a = len(occ_a)
        count_b = len(occ_b)

        dup_flags = build_duplicate_flags_for_key(key, occ_a, occ_b)

        # Case 1: Only in File A -> all occurrences are missing
        if count_b == 0:
            for row_a in occ_a:
                unmatched_file_a.append(
                    UnmatchedOccurrence(
                        row=row_a,
                        relationship=MatchingRelationship.UNMATCHED_BASELINE,
                        duplicate_flags=dup_flags,
                    )
                )
            if dup_flags.is_duplicate:
                duplicate_groups.append(
                    build_duplicate_group_info(
                        key,
                        occ_a,
                        occ_b,
                        matched_pairs_count=0,
                        unmatched_a_count=count_a,
                        unmatched_b_count=0,
                    )
                )
            continue

        # Case 2: Only in File B -> all occurrences are new
        if count_a == 0:
            for row_b in occ_b:
                unmatched_file_b.append(
                    UnmatchedOccurrence(
                        row=row_b,
                        relationship=MatchingRelationship.UNMATCHED_TARGET,
                        duplicate_flags=dup_flags,
                    )
                )
            if dup_flags.is_duplicate:
                duplicate_groups.append(
                    build_duplicate_group_info(
                        key,
                        occ_a,
                        occ_b,
                        matched_pairs_count=0,
                        unmatched_a_count=0,
                        unmatched_b_count=count_b,
                    )
                )
            continue

        # Case 3: Fast path for standard 1-to-1 key
        relationship = _determine_relationship(count_a, count_b)
        if count_a == 1 and count_b == 1:
            diffs, _exact = compare_record_fields(
                occ_a[0],
                occ_b[0],
                compared_field_pairs=compared_field_pairs,
                rules=field_rules,
            )
            matched_pairs.append(
                MatchedOccurrencePair(
                    row_a=occ_a[0],
                    row_b=occ_b[0],
                    relationship=relationship,
                    duplicate_flags=dup_flags,
                    field_differences=diffs,
                )
            )
            continue

        # Case 4: Duplicate group present on one or both sides
        paired_a_indices: set[int] = set()
        paired_b_indices: set[int] = set()
        selected_pairs: List[Tuple[int, int, List[FieldDifference]]] = []

        if count_a * count_b <= MAX_SIMILARITY_MATRIX_CELLS:
            candidates: List[
                Tuple[int, int, int, int, int, int, List[FieldDifference]]
            ] = []
            for idx_a, row_a in enumerate(occ_a):
                for idx_b, row_b in enumerate(occ_b):
                    diffs, raw_exact = compare_record_fields(
                        row_a,
                        row_b,
                        compared_field_pairs=compared_field_pairs,
                        rules=field_rules,
                    )
                    candidates.append(
                        (
                            len(diffs),
                            -raw_exact,
                            row_a.excel_row_number,
                            row_b.excel_row_number,
                            idx_a,
                            idx_b,
                            diffs,
                        )
                    )
            candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            for _dlen, _neg_ex, _ra, _rb, idx_a, idx_b, diffs in candidates:
                if idx_a in paired_a_indices or idx_b in paired_b_indices:
                    continue
                paired_a_indices.add(idx_a)
                paired_b_indices.add(idx_b)
                selected_pairs.append((idx_a, idx_b, diffs))
        else:
            # Deterministic positional pairing for massive duplicate buckets
            fallback_group_count += 1
            limit = min(count_a, count_b)
            for idx in range(limit):
                diffs, _exact = compare_record_fields(
                    occ_a[idx],
                    occ_b[idx],
                    compared_field_pairs=compared_field_pairs,
                    rules=field_rules,
                )
                paired_a_indices.add(idx)
                paired_b_indices.add(idx)
                selected_pairs.append((idx, idx, diffs))

        # Emit pairs ordered deterministically by File A row number
        selected_pairs.sort(key=lambda pair: occ_a[pair[0]].excel_row_number)
        for idx_a, idx_b, diffs in selected_pairs:
            matched_pairs.append(
                MatchedOccurrencePair(
                    row_a=occ_a[idx_a],
                    row_b=occ_b[idx_b],
                    relationship=relationship,
                    duplicate_flags=dup_flags,
                    field_differences=diffs,
                )
            )

        unmatched_a_count = 0
        for idx_a, row_a in enumerate(occ_a):
            if idx_a not in paired_a_indices:
                unmatched_a_count += 1
                unmatched_file_a.append(
                    UnmatchedOccurrence(
                        row=row_a,
                        relationship=relationship,
                        duplicate_flags=dup_flags,
                    )
                )

        unmatched_b_count = 0
        for idx_b, row_b in enumerate(occ_b):
            if idx_b not in paired_b_indices:
                unmatched_b_count += 1
                unmatched_file_b.append(
                    UnmatchedOccurrence(
                        row=row_b,
                        relationship=relationship,
                        duplicate_flags=dup_flags,
                    )
                )

        duplicate_groups.append(
            build_duplicate_group_info(
                key,
                occ_a,
                occ_b,
                matched_pairs_count=len(selected_pairs),
                unmatched_a_count=unmatched_a_count,
                unmatched_b_count=unmatched_b_count,
            )
        )

    return MatchingOutcome(
        matched_pairs=matched_pairs,
        unmatched_file_a=unmatched_file_a,
        unmatched_file_b=unmatched_file_b,
        duplicate_groups=duplicate_groups,
        fallback_group_count=fallback_group_count,
    )
