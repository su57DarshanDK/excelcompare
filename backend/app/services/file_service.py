"""File-processing service boundary for secure, immutable workbook intake."""

from dataclasses import dataclass, field
import logging
from pathlib import Path
from typing import Callable, List, TypeVar

from app.core.config import Settings
from app.core.security import (
    build_upload_failure_diagnostics,
    compute_sha256,
    detect_excel_content_format,
    sanitize_filename,
    secure_temp_workspace,
    validate_excel_extension,
    validate_file_size,
)
from app.schemas.comparison import WorkbookMetadataSchema

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass(frozen=True)
class ValidatedWorkbookPayload:
    """Validated workbook bytes and immutable metadata ready for staged processing."""

    safe_filename: str
    declared_extension: str
    extension: str  # Detected format key (".xlsx", ".xls", or "html_table_xls")
    file_extension: str  # Staged suffix on disk (".xlsx", ".xls", or ".html")
    size_bytes: int
    sha256_digest: str
    content: bytes
    warnings: List[str] = field(default_factory=list)


class FileProcessingBoundaryService:
    """Enforces security, immutability, and temp cleanup around uploaded workbooks.

    Original uploaded files are never mutated or exposed publicly. Processing
    takes place strictly inside isolated temporary workspaces that are purged
    immediately upon completion or failure.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def validate_upload(self, filename: str, content: bytes) -> ValidatedWorkbookPayload:
        """Validate filename, extension, size, and true Excel format with safe diagnostics."""
        stage = "filename_sanitization"
        safe_name = filename
        try:
            safe_name = sanitize_filename(filename)

            stage = "extension_check"
            declared_ext = validate_excel_extension(
                safe_name, self._settings.allowed_extensions_set
            )

            stage = "size_check"
            size_bytes = len(content)
            validate_file_size(size_bytes, self._settings.max_upload_size_bytes)

            stage = "content_format_detection"
            detected = detect_excel_content_format(content, declared_ext)
        except Exception as exc:
            diag = build_upload_failure_diagnostics(
                filename=safe_name,
                content=content,
                stage=stage,
                exc=exc,
            )
            logger.warning("Upload validation failed diagnostics=%s", diag)
            raise

        warnings: List[str] = []
        if detected.mismatch_warning:
            warnings.append(detected.mismatch_warning)
            logger.warning(
                "Format notice for %s: declared=%s actual=%s",
                safe_name,
                declared_ext,
                detected.actual_format,
            )

        digest = compute_sha256(content)
        logger.info(
            "Validated workbook intake: filename=%s declared=%s actual=%s size=%d sha256=%s",
            safe_name,
            declared_ext,
            detected.actual_format,
            size_bytes,
            digest[:12],
        )
        return ValidatedWorkbookPayload(
            safe_filename=safe_name,
            declared_extension=declared_ext,
            extension=detected.actual_format,
            file_extension=detected.file_extension,
            size_bytes=size_bytes,
            sha256_digest=digest,
            content=content,
            warnings=warnings,
        )

    def to_metadata(self, payload: ValidatedWorkbookPayload) -> WorkbookMetadataSchema:
        """Convert validated payload to non-sensitive metadata schema."""
        return WorkbookMetadataSchema(
            original_filename=payload.safe_filename,
            extension=payload.extension,
            size_bytes=payload.size_bytes,
            sha256_digest=payload.sha256_digest,
        )

    def run_in_isolated_workspace(
        self,
        payload: ValidatedWorkbookPayload,
        processor: Callable[[Path], T],
    ) -> T:
        """Write an isolated staged copy, run processor, and guarantee cleanup."""
        with secure_temp_workspace(self._settings.resolved_temp_dir) as workspace:
            staged_path = workspace / f"source{payload.file_extension}"
            staged_path.write_bytes(payload.content)
            return processor(staged_path)
