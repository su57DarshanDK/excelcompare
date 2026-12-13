"""Duplicate-aware deterministic Excel comparison engine (Phase 3)."""

from app.comparison.comparison_orchestrator import ComparisonOrchestrator
from app.comparison.normalization import ALGORITHM_VERSION

__all__ = [
    "ALGORITHM_VERSION",
    "ComparisonOrchestrator",
]
