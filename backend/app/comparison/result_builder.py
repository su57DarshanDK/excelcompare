"""Builds summary counts, diagnostics, and full ComparisonResult models."""

from datetime import datetime, timezone
from typing import Dict, List

from app.comparison.key_builder import IndexedSourceRow
from app.comparison.matching_engine import (
    PAIRING_STRATEGY_DESCRIPTION,
    MatchingOutcome,
)
from app.comparison.normalization import (
    ALGORITHM_VERSION,
    describe_active_rules,
)
from app.schemas.comparison import (
    ComparisonDiagnostics,
    ComparisonRecord,
    ComparisonResult,
    ComparisonSummary,
    FieldComparisonRules,
    RecordClassification,
)


def build_comparison_summary(
    *,
    total_file_a_records: int,
    total_file_b_records: int,
    records: List[ComparisonRecord],
    outcome: MatchingOutcome,
    invalid_a: List[IndexedSourceRow],
    invalid_b: List[IndexedSourceRow],
) -> ComparisonSummary:
    """Compute mutually exclusive primary counts plus orthogonal duplicate counts."""
    matched_count = 0
    changed_count = 0
    missing_count = 0
    new_count = 0
    duplicate_rows = 0

    for rec in records:
        if rec.classification == RecordClassification.MATCHED:
            matched_count += 1
        elif rec.classification == RecordClassification.CHANGED:
            changed_count += 1
        elif rec.classification == RecordClassification.MISSING:
            missing_count += 1
        elif rec.classification == RecordClassification.NEW:
            new_count += 1

        if rec.duplicate_flags.is_duplicate:
            duplicate_rows += 1

    return ComparisonSummary(
        total_file_a_records=total_file_a_records,
        total_file_b_records=total_file_b_records,
        matched_records=matched_count,
        changed_records=changed_count,
        missing_records=missing_count,
        new_records=new_count,
        duplicate_groups=len(outcome.duplicate_groups),
        duplicate_rows=duplicate_rows,
        invalid_file_a_records=len(invalid_a),
        invalid_file_b_records=len(invalid_b),
    )


def build_comparison_result(
    *,
    comparison_id: str,
    workspace_id: str,
    baseline_filename: str = "",
    target_filename: str = "",
    disabled_comparison_fields: List[str] | None = None,
    configuration: Dict[str, object],
    field_rules: FieldComparisonRules,
    trim_key_whitespace: bool,
    case_sensitive_ids: bool,
    total_file_a_records: int,
    total_file_b_records: int,
    records: List[ComparisonRecord],
    outcome: MatchingOutcome,
    invalid_a: List[IndexedSourceRow],
    invalid_b: List[IndexedSourceRow],
    execution_time_ms: float,
    warnings: List[str],
) -> ComparisonResult:
    """Assemble the full ComparisonResult payload with diagnostics and audit trail."""
    summary = build_comparison_summary(
        total_file_a_records=total_file_a_records,
        total_file_b_records=total_file_b_records,
        records=records,
        outcome=outcome,
        invalid_a=invalid_a,
        invalid_b=invalid_b,
    )

    total_processed = total_file_a_records + total_file_b_records
    seconds = max(execution_time_ms / 1000.0, 0.0001)
    records_per_second = round(total_processed / seconds, 1)

    if outcome.fallback_group_count > 0:
        warnings.append(
            f"{outcome.fallback_group_count} oversized duplicate group(s) exceeded 2,500 candidate pairs and used deterministic row-order pairing."
        )

    diagnostics = ComparisonDiagnostics(
        execution_time_ms=round(execution_time_ms, 2),
        records_per_second=records_per_second,
        normalization_rules_applied=describe_active_rules(
            trim_key_whitespace=trim_key_whitespace,
            case_sensitive_ids=case_sensitive_ids,
            field_rules=field_rules,
        ),
        pairing_strategy=PAIRING_STRATEGY_DESCRIPTION,
        duplicate_pairing_fallback_groups=outcome.fallback_group_count,
        warnings=warnings,
    )

    return ComparisonResult(
        comparison_id=comparison_id,
        workspace_id=workspace_id,
        status="completed",
        baseline_filename=baseline_filename,
        target_filename=target_filename,
        disabled_comparison_fields=list(disabled_comparison_fields or []),
        summary=summary,
        configuration=configuration,
        field_rules=field_rules,
        diagnostics=diagnostics,
        duplicate_groups=outcome.duplicate_groups,
        created_at=datetime.now(timezone.utc),
        algorithm_version=ALGORITHM_VERSION,
        results=records,
    )
