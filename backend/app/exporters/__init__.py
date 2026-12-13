"""Report exporter domain boundary (OpenPyXL Excel & ReportLab PDF in later phases)."""

from pathlib import Path
from typing import Any, Dict, Protocol


class BaseReportExporter(Protocol):
    """Protocol for Excel and PDF comparison report generators."""

    def export(self, report_data: Dict[str, Any], destination: Path) -> Path:
        """Render comparison results into an output artifact at destination."""
        ...
