"""Deterministic identifier and field-value normalization helpers."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
from typing import List, Optional, Tuple
import unicodedata

from app.schemas.comparison import FieldComparisonRules

ALGORITHM_VERSION = "3.0.0"

_LEADING_ZERO_INT_RE = re.compile(r"^[+-]?0\d+$")
_NUMERIC_TEXT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d %b %Y",
    "%d %B %Y",
)


def normalize_unicode_text(value: Optional[str]) -> str:
    """Normalize Unicode representation (NFC) and convert NBSP to standard space."""
    if value is None:
        return ""
    return unicodedata.normalize("NFC", str(value)).replace("\xa0", " ")


def normalize_identifier_component(
    raw_value: Optional[str],
    *,
    trim_whitespace: bool = True,
    case_sensitive: bool = False,
) -> Tuple[str, bool, Optional[str]]:
    """Normalize a single identification column value without altering internal structure.

    - Preserves leading zeros (never coerces to numeric).
    - Preserves internal punctuation (dashes, slashes, dots inside RC numbers).
    - Flags empty / whitespace-only / null values as invalid.
    """
    text = normalize_unicode_text(raw_value)
    if text.strip() == "":
        return "", False, "Value is blank or whitespace-only."

    normalized = text.strip() if trim_whitespace else text
    if not case_sensitive:
        normalized = normalized.casefold()
    return normalized, True, None


def try_parse_iso_date(value: str) -> Optional[str]:
    """Attempt deterministic date parsing into ISO YYYY-MM-DD (or datetime ISO)."""
    candidate = value.strip()
    if not candidate:
        return None

    # ISO date / datetime strings (e.g. 2026-11-30 or 2026-11-30T00:00:00)
    try:
        if len(candidate) == 10 and candidate[4] == "-" and candidate[7] == "-":
            return date.fromisoformat(candidate).isoformat()
        if "T" in candidate:
            dt = datetime.fromisoformat(candidate)
            if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and dt.microsecond == 0:
                return dt.date().isoformat()
            return dt.isoformat()
    except ValueError:
        pass

    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(candidate, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def try_normalize_decimal(value: str) -> Optional[Decimal]:
    """Parse strict numeric string without erasing meaningful leading zeros."""
    candidate = value.strip().replace(",", "")
    if not candidate or not _NUMERIC_TEXT_RE.match(candidate):
        return None
    # Preserve leading-zero string identifiers like '00123' as text, not numeric 123
    int_part = candidate.lstrip("+-").split(".", 1)[0]
    if len(int_part) > 1 and int_part.startswith("0") and _LEADING_ZERO_INT_RE.match(int_part):
        return None
    try:
        dec = Decimal(candidate)
        if dec.is_nan() or dec.is_infinite():
            return None
        return dec.normalize()
    except InvalidOperation:
        return None


def normalize_field_value(
    raw_value: Optional[str],
    rules: FieldComparisonRules,
) -> Tuple[str, List[str]]:
    """Normalize a comparison field value according to configured rules.

    Returns (comparable_key, applied_rules). Never silently collapses distinct values
    unless the corresponding normalization rule is active.
    """
    applied: List[str] = ["unicode_nfc"]
    text = normalize_unicode_text(raw_value)

    if rules.treat_blank_and_null_equal and text.strip() == "":
        applied.append("blank_null_equivalence")
        return "", applied

    if rules.trim_field_whitespace:
        stripped = text.strip()
        if stripped != text:
            applied.append("trim_whitespace")
        text = stripped

    if rules.normalize_dates:
        parsed_date = try_parse_iso_date(text)
        if parsed_date is not None:
            applied.append("date_iso_normalization")
            return f"DATE:{parsed_date}", applied

    if rules.normalize_numeric_values:
        parsed_num = try_normalize_decimal(text)
        if parsed_num is not None:
            applied.append("numeric_decimal_normalization")
            return f"NUM:{parsed_num:f}", applied

    if not rules.case_sensitive_values:
        applied.append("case_insensitive")
        text = text.casefold()
    else:
        applied.append("case_sensitive")

    return f"TXT:{text}", applied


def describe_active_rules(
    *,
    trim_key_whitespace: bool,
    case_sensitive_ids: bool,
    field_rules: FieldComparisonRules,
) -> List[str]:
    """Return human-readable audit list of all active normalization rules."""
    rules: List[str] = ["unicode_nfc", "leading_zero_preservation"]
    if trim_key_whitespace:
        rules.append("id_trim_whitespace")
    rules.append(
        "id_case_sensitive" if case_sensitive_ids else "id_case_insensitive"
    )
    if field_rules.trim_field_whitespace:
        rules.append("field_trim_whitespace")
    rules.append(
        "field_case_sensitive"
        if field_rules.case_sensitive_values
        else "field_case_insensitive"
    )
    if field_rules.normalize_dates:
        rules.append("field_date_iso_normalization")
    if field_rules.normalize_numeric_values:
        rules.append("field_numeric_decimal_normalization")
    if field_rules.treat_blank_and_null_equal:
        rules.append("field_blank_null_equivalence")
    return rules
