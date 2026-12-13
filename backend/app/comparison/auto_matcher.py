"""Automatic column mapping and identification column selector."""

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.schemas.comparison import AutoCompareCandidate, ColumnMapping, IdentifierMode
from app.schemas.workspace import PreviewRow, WorksheetSummary
from app.services.workbook_service import WorkbookService

_ID_TOKEN_RE = re.compile(
    r"(?:^|[_\s-])(id|no|num|number|code|key|rc|prc|reg|registration|emp|employee|invoice|card|account|serial|ref)(?:$|[_\s-])",
    re.IGNORECASE,
)
_NON_ID_TOKEN_RE = re.compile(
    r"(?:date|dt|time|timestamp|qty|quantity|amount|price|total|balance|status|type|remark|notes|address|email|phone|mobile)",
    re.IGNORECASE,
)
_EXACT_DATE_LIKE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}")

_COLUMN_SYNONYMS: Dict[str, str] = {
    "rc number": "registration number",
    "rc no": "registration number",
    "reg no": "registration number",
    "registration no": "registration number",
    "owner": "owner name",
    "customer": "customer name",
}


@dataclass
class AutoMatchPlan:
    """Result of inspecting common columns and scoring ID candidates."""

    confident: bool
    configuration_identifier: Optional[str]
    column_mappings: List[ColumnMapping]
    candidates: List[AutoCompareCandidate]
    reason: str


def _canonical_header(name: str) -> str:
    norm = re.sub(r"[^a-z0-9]+", " ", name.strip().lower()).strip()
    return _COLUMN_SYNONYMS.get(norm, norm)


def _column_uniqueness(rows: Sequence[PreviewRow], col_key: str) -> Tuple[float, float]:
    """Return (uniqueness_ratio, non_blank_ratio) without altering leading zeros."""
    if not rows:
        return 0.0, 0.0
    values = [r.cells.get(col_key, "").strip() for r in rows]
    non_blank = [v for v in values if v != ""]
    if not non_blank:
        return 0.0, 0.0
    non_blank_ratio = len(non_blank) / len(rows)
    uniqueness_ratio = len(set(non_blank)) / len(non_blank)
    return uniqueness_ratio, non_blank_ratio


def _looks_like_dates(rows: Sequence[PreviewRow], col_key: str) -> bool:
    sample = [r.cells.get(col_key, "").strip() for r in rows[:40]]
    non_blank = [v for v in sample if v]
    if not non_blank:
        return False
    date_hits = sum(1 for v in non_blank if _EXACT_DATE_LIKE_RE.match(v))
    return (date_hits / len(non_blank)) >= 0.7


def find_common_column_pairs(
    workbook_service: WorkbookService,
    workspace_id: str,
    sheet_a: WorksheetSummary,
    sheet_b: WorksheetSummary,
) -> List[Tuple[str, str]]:
    """Pair columns across File 1 and File 2 cleanly using exact, canonical, and fuzzy matches."""
    pairs: List[Tuple[str, str]] = []
    used_a: Set[str] = set()
    used_b: Set[str] = set()

    suggestions = workbook_service.suggest_column_mappings(
        workspace_id=workspace_id,
        sheet_a_summary=sheet_a,
        sheet_b_summary=sheet_b,
    )
    for sug in suggestions.suggestions:
        if (
            sug.confidence in ("exact_normalized", "token_similarity")
            and sug.source_column not in used_a
            and sug.target_column not in used_b
        ):
            pairs.append((sug.source_column, sug.target_column))
            used_a.add(sug.source_column)
            used_b.add(sug.target_column)

    # Secondary synonym matching for unmatched columns
    canon_b: Dict[str, List[str]] = {}
    for col_b in sheet_b.headers:
        if col_b.key not in used_b:
            canon_b.setdefault(_canonical_header(col_b.name), []).append(col_b.key)

    for col_a in sheet_a.headers:
        if col_a.key in used_a:
            continue
        targets = canon_b.get(_canonical_header(col_a.name), [])
        available = [t for t in targets if t not in used_b]
        if len(available) == 1:
            pairs.append((col_a.key, available[0]))
            used_a.add(col_a.key)
            used_b.add(available[0])

    return pairs


def resolve_auto_match_plan(
    *,
    workbook_service: WorkbookService,
    workspace_id: str,
    sheet_a: WorksheetSummary,
    sheet_b: WorksheetSummary,
    rows_a: Sequence[PreviewRow],
    rows_b: Sequence[PreviewRow],
    requested_identifier_column: Optional[str] = None,
) -> AutoMatchPlan:
    """Resolve column mappings and automatically detect the best identification column."""
    pairs = find_common_column_pairs(workbook_service, workspace_id, sheet_a, sheet_b)
    if not pairs:
        return AutoMatchPlan(
            confident=False,
            configuration_identifier=None,
            column_mappings=[],
            candidates=[],
            reason=(
                "No common columns could be matched automatically between Excel File 1 and Excel File 2."
            ),
        )

    scored: List[Tuple[float, AutoCompareCandidate]] = []
    pair_map = {src: tgt for src, tgt in pairs}

    for src, tgt in pairs:
        uniq_a, fill_a = _column_uniqueness(rows_a, src)
        uniq_b, fill_b = _column_uniqueness(rows_b, tgt)
        avg_uniq = (uniq_a + uniq_b) / 2.0
        min_fill = min(fill_a, fill_b)

        score = avg_uniq * 60.0 + min_fill * 15.0
        reasons: List[str] = []

        if _ID_TOKEN_RE.search(src):
            score += 35.0
            reasons.append("identifier-like header name")
        if _NON_ID_TOKEN_RE.search(src):
            score -= 30.0
        if _looks_like_dates(rows_a, src) or _looks_like_dates(rows_b, tgt):
            score -= 40.0

        reasons.append(f"~{round(avg_uniq * 100)}% unique values")

        scored.append(
            (
                score,
                AutoCompareCandidate(
                    column_name=src,
                    target_column=tgt,
                    uniqueness_a=round(uniq_a, 3),
                    uniqueness_b=round(uniq_b, 3),
                    reason=", ".join(reasons),
                ),
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    candidates = [item[1] for item in scored]

    chosen_id: Optional[str] = None
    confident = False
    reason = ""

    if requested_identifier_column:
        if requested_identifier_column not in pair_map:
            return AutoMatchPlan(
                confident=False,
                configuration_identifier=None,
                column_mappings=[],
                candidates=candidates,
                reason=(
                    f"Selected column '{requested_identifier_column}' could not be paired across both workbooks. "
                    "Please choose a matching column."
                ),
            )
        chosen_id = requested_identifier_column
        confident = True
        reason = f"User selected matching column '{chosen_id}'."
    else:
        top_score, top_cand = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else -999.0
        top_avg_uniq = (top_cand.uniqueness_a + top_cand.uniqueness_b) / 2.0

        # Confident when a single clear ID column leads, has high uniqueness (>=0.70) or ID naming,
        # and is not tied in score with another non-trivial column.
        has_id_name = bool(_ID_TOKEN_RE.search(top_cand.column_name))
        is_distinct_winner = (top_score - second_score) >= 8.0 or len(scored) == 1

        if (
            (has_id_name and top_avg_uniq >= 0.50 and is_distinct_winner)
            or (top_avg_uniq >= 0.90 and not _NON_ID_TOKEN_RE.search(top_cand.column_name) and is_distinct_winner)
        ):
            chosen_id = top_cand.column_name
            confident = True
            reason = f"Automatically matched using '{chosen_id}' ({top_cand.reason})."
        else:
            confident = False
            reason = (
                "Could not confidently determine the matching column automatically. "
                "Please select the matching column."
            )

    if not confident or not chosen_id:
        return AutoMatchPlan(
            confident=False,
            configuration_identifier=None,
            column_mappings=[],
            candidates=candidates,
            reason=reason,
        )

    mappings = [
        ColumnMapping(
            source_column=src,
            target_column=tgt,
            is_identifier=(src == chosen_id),
            compare_values=(src != chosen_id),
        )
        for src, tgt in pairs
    ]
    return AutoMatchPlan(
        confident=True,
        configuration_identifier=chosen_id,
        column_mappings=mappings,
        candidates=candidates,
        reason=reason,
    )
