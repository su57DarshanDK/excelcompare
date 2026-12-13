"""Orchestrates end-to-end deterministic workbook comparison execution."""

import time
from typing import Dict, List, Optional, Tuple
import uuid

from app.comparison.classifier import classify_all_records
from app.comparison.duplicate_detector import group_occurrences_by_key
from app.comparison.key_builder import IndexedSourceRow, extract_row_key
from app.comparison.matching_engine import execute_multiset_matching
from app.comparison.result_builder import build_comparison_result
from app.schemas.comparison import ComparisonResult, FieldComparisonRules
from app.schemas.workspace import PreviewRow, WorkspaceConfigurationRequest


class ComparisonOrchestrator:
    """Executes duplicate-aware, auditable comparison over two worksheet datasets."""

    def run(
        self,
        *,
        workspace_id: str,
        configuration: WorkspaceConfigurationRequest,
        rows_a: List[PreviewRow],
        rows_b: List[PreviewRow],
        field_rules: Optional[FieldComparisonRules] = None,
        comparison_id: Optional[str] = None,
        extra_warnings: Optional[List[str]] = None,
        baseline_filename: str = "",
        target_filename: str = "",
    ) -> ComparisonResult:
        """Execute full Phase 3 reconciliation in memory using single-pass row slices."""
        started = time.perf_counter()
        resolved_rules = field_rules or FieldComparisonRules()
        resolved_cmp_id = comparison_id or f"cmp_{uuid.uuid4().hex[:16]}"
        warnings: List[str] = list(extra_warnings or [])

        # Build explicit source->target mapping lookup from validated configuration
        source_to_target: Dict[str, str] = {
            m.source_column: m.target_column
            for m in configuration.column_mappings
        }

        id_pairs_a: List[Tuple[str, str]] = [
            (col, col) for col in configuration.identifier_columns
        ]
        id_pairs_b: List[Tuple[str, str]] = [
            (col, source_to_target[col]) for col in configuration.identifier_columns
        ]

        compared_field_pairs: List[Tuple[str, str]] = [
            (field, source_to_target[field])
            for field in configuration.compared_fields
            if field in source_to_target
        ]

        # Extract & validate identification keys for every populated row
        indexed_a: List[IndexedSourceRow] = []
        invalid_a: List[IndexedSourceRow] = []
        for row in rows_a:
            item = extract_row_key(
                row,
                side="file_a",
                sheet_name=configuration.file_a_sheet,
                id_columns_for_side=id_pairs_a,
                trim_whitespace=configuration.trim_whitespace,
                case_sensitive_ids=configuration.case_sensitive_ids,
            )
            if item.is_valid:
                indexed_a.append(item)
            else:
                invalid_a.append(item)

        indexed_b: List[IndexedSourceRow] = []
        invalid_b: List[IndexedSourceRow] = []
        for row in rows_b:
            item = extract_row_key(
                row,
                side="file_b",
                sheet_name=configuration.file_b_sheet,
                id_columns_for_side=id_pairs_b,
                trim_whitespace=configuration.trim_whitespace,
                case_sensitive_ids=configuration.case_sensitive_ids,
            )
            if item.is_valid:
                indexed_b.append(item)
            else:
                invalid_b.append(item)

        if invalid_a or invalid_b:
            warnings.append(
                f"Isolated {len(invalid_a)} invalid key row(s) in File A and "
                f"{len(invalid_b)} invalid key row(s) in File B prior to matching."
            )

        grouped_a = group_occurrences_by_key(indexed_a)
        grouped_b = group_occurrences_by_key(indexed_b)

        outcome = execute_multiset_matching(
            grouped_a,
            grouped_b,
            compared_field_pairs=compared_field_pairs,
            field_rules=resolved_rules,
        )

        records = classify_all_records(outcome, invalid_a, invalid_b)
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        id_set = set(configuration.identifier_columns)
        compared_set = set(configuration.compared_fields)
        disabled_fields = [
            m.source_column
            for m in configuration.column_mappings
            if m.source_column not in id_set and m.source_column not in compared_set
        ]

        return build_comparison_result(
            comparison_id=resolved_cmp_id,
            workspace_id=workspace_id,
            baseline_filename=baseline_filename,
            target_filename=target_filename,
            disabled_comparison_fields=disabled_fields,
            configuration=configuration.model_dump(mode="json"),
            field_rules=resolved_rules,
            trim_key_whitespace=configuration.trim_whitespace,
            case_sensitive_ids=configuration.case_sensitive_ids,
            total_file_a_records=len(rows_a),
            total_file_b_records=len(rows_b),
            records=records,
            outcome=outcome,
            invalid_a=invalid_a,
            invalid_b=invalid_b,
            execution_time_ms=elapsed_ms,
            warnings=warnings,
        )
