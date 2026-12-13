"""Security & data privacy boundaries for Excel file intake and temp storage."""

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import logging
import os
from pathlib import Path
import re
import shutil
import time
from typing import Dict, FrozenSet, Iterator, List, Optional, Tuple
import uuid
from zipfile import BadZipFile, ZipFile

from app.core.exceptions import FileSecurityError, WorkbookProcessingError

logger = logging.getLogger(__name__)

# Magic-byte signatures for supported Excel containers
XLSX_ZIP_SIGNATURES = (
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"PK\x07\x08",
)
XLS_OLE2_SIGNATURE = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
_ENCRYPTED_PACKAGE_UTF16 = (
    b"E\x00n\x00c\x00r\x00y\x00p\x00t\x00e\x00d\x00P\x00a\x00c\x00k\x00a\x00g\x00e"
)

HTML_TABLE_XLS_FORMAT = "html_table_xls"
_IGNORED_HTML_TAGS = frozenset({"script", "style", "iframe", "object", "embed", "noscript"})
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class DetectedExcelFormat:
    """Result of content-based Excel format verification."""

    actual_format: str  # ".xlsx", ".xls", or "html_table_xls"
    file_extension: str  # Staged file suffix on disk (".xlsx", ".xls", or ".html")
    mismatch_warning: Optional[str] = None
    encoding: Optional[str] = None


class _HtmlTableStructureValidator(HTMLParser):
    """Inspects decoded markup to verify structured spreadsheet tables (not arbitrary HTML)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._table_depth = 0
        self._current_rows = 0
        self._current_row_cells = 0
        self._current_max_cols = 0
        self._current_has_th = False
        self.valid_tables = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in _IGNORED_HTML_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._current_rows = 0
                self._current_row_cells = 0
                self._current_max_cols = 0
                self._current_has_th = False
        elif self._table_depth == 1 and t == "tr":
            self._current_rows += 1
            self._current_row_cells = 0
        elif self._table_depth == 1 and t in ("th", "td"):
            colspan = 1
            for k, v in attrs:
                if k.lower() == "colspan" and v and v.isdigit():
                    colspan = max(1, min(64, int(v)))
            self._current_row_cells += colspan
            if t == "th":
                self._current_has_th = True
            self._current_max_cols = max(self._current_max_cols, self._current_row_cells)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _IGNORED_HTML_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t == "table" and self._table_depth > 0:
            if self._table_depth == 1:
                if self._current_rows >= 2 and (
                    self._current_max_cols >= 2 or self._current_has_th
                ):
                    self.valid_tables += 1
            self._table_depth -= 1


def decode_text_with_bom(content: bytes) -> Optional[Tuple[str, str]]:
    """Decode UTF-16LE/BE or UTF-8 text safely when BOM or non-binary text is present."""
    if content.startswith(b"\xff\xfe"):
        try:
            return content[2:].decode("utf-16-le"), "utf-16-le"
        except UnicodeDecodeError:
            return None
    if content.startswith(b"\xfe\xff"):
        try:
            return content[2:].decode("utf-16-be"), "utf-16-be"
        except UnicodeDecodeError:
            return None
    if content.startswith(b"\xef\xbb\xbf"):
        try:
            return content[3:].decode("utf-8"), "utf-8-sig"
        except UnicodeDecodeError:
            return None

    if b"\x00" not in content[:4096]:
        try:
            return content.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            return None

    return None


def _is_legitimate_html_excel_export(decoded_text: str) -> bool:
    """Verify decoded text is a structured HTML-table Excel export, not arbitrary HTML."""
    head_lower = decoded_text[:8192].lstrip().lower()
    has_table_markup = "<table" in head_lower and "<tr" in decoded_text.lower()
    if not has_table_markup:
        return False

    has_office_excel_ns = (
        "urn:schemas-microsoft-com:office:excel" in head_lower
        or "progid=excel.sheet" in head_lower
        or "excel.sheet" in head_lower
    )

    validator = _HtmlTableStructureValidator()
    try:
        validator.feed(decoded_text)
        validator.close()
    except Exception:
        return False

    if validator.valid_tables >= 1:
        return True
    if has_office_excel_ns and "<td" in decoded_text.lower():
        return True
    return False


def classify_signature_and_mime(content: bytes) -> Tuple[str, str]:
    """Identify safe binary signature label and MIME type from file bytes."""
    if not content:
        return "EMPTY", "application/x-empty"

    header = content[:32]
    if any(header.startswith(sig) for sig in XLSX_ZIP_SIGNATURES):
        try:
            with ZipFile(BytesIO(content)) as zf:
                names = {n.lstrip("./").lower() for n in zf.namelist()}
            if "[content_types].xml" in names and "xl/workbook.xml" in names:
                return (
                    "ZIP_PK0304_OPENXML_XLSX",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
        except Exception:
            return "ZIP_PK0304_CORRUPTED", "application/zip"
        return "ZIP_PK0304_NON_EXCEL", "application/zip"

    if header.startswith(XLS_OLE2_SIGNATURE):
        if _ENCRYPTED_PACKAGE_UTF16 in content[:131072]:
            return "OLE2_ENCRYPTED_OOXML", "application/x-ole-storage"
        return "OLE2_CFBF", "application/vnd.ms-excel"

    if header.startswith(b"MZ"):
        return "PE_MZ_EXECUTABLE", "application/x-dosexec"
    if header.startswith(b"\x7fELF"):
        return "ELF_EXECUTABLE", "application/x-executable"

    if header.startswith(b"\xff\xfe"):
        decoded = decode_text_with_bom(content[:8192])
        if decoded and "<table" in decoded[0].lower():
            return "UTF16_LE_BOM_HTML_TABLE", "text/html; charset=utf-16le"
        return "UTF16_LE_BOM", "text/plain; charset=utf-16le"

    if header.startswith(b"\xfe\xff"):
        return "UTF16_BE_BOM", "text/plain; charset=utf-16be"
    if header.startswith(b"\xef\xbb\xbf"):
        return "UTF8_BOM", "text/plain; charset=utf-8"

    sample_lower = content[:2048].lstrip().lower()
    if (
        sample_lower.startswith((b"<!doctype", b"<html", b"<table", b"<div", b"<head", b"<body"))
        or b"<html" in sample_lower[:512]
        or b"<table" in sample_lower[:512]
    ):
        return "HTML_MARKUP", "text/html"
    if sample_lower.startswith(b"<?xml"):
        return "XML_TEXT", "application/xml"
    if _looks_like_text_or_csv(content[:2048]):
        return "PLAIN_TEXT_OR_CSV", "text/plain"

    return "UNKNOWN_BINARY", "application/octet-stream"


def build_upload_failure_diagnostics(
    filename: str,
    content: bytes,
    stage: str,
    exc: Exception,
) -> Dict[str, object]:
    """Build non-sensitive diagnostic metadata for a failed upload without cell data."""
    sig_label, mime_type = classify_signature_and_mime(content)
    return {
        "actual_filename": filename,
        "file_size": len(content),
        "first_32_bytes_hex": content[:32].hex(" "),
        "detected_mime_type": mime_type,
        "detected_file_signature": sig_label,
        "validation_stage": stage,
        "exception_class": type(exc).__name__,
        "reason": str(exc),
    }


def sanitize_filename(filename: str) -> str:
    """Sanitize an uploaded filename to prevent path traversal and injection."""
    if not filename or "\x00" in filename:
        raise FileSecurityError(
            message="Invalid filename provided.",
            code="INVALID_FILENAME",
        )

    base_name = Path(filename.replace("\\", "/")).name.strip()
    if not base_name or base_name in {".", ".."}:
        raise FileSecurityError(
            message="Filename cannot be empty or relative.",
            code="INVALID_FILENAME",
        )

    sanitized = _SAFE_FILENAME_RE.sub("_", base_name).strip()
    return sanitized[:180]


def validate_excel_extension(
    filename: str, allowed_extensions: FrozenSet[str]
) -> str:
    """Validate that a filename carries an allowed Excel extension."""
    ext = Path(filename).suffix.lower()
    if ext not in allowed_extensions:
        allowed_str = ", ".join(sorted(allowed_extensions))
        raise FileSecurityError(
            message=f"Unsupported file extension '{ext or 'none'}'. Allowed: {allowed_str}.",
            code="UNSUPPORTED_FILE_TYPE",
        )
    return ext


def validate_file_size(size_bytes: int, max_size_bytes: int) -> None:
    """Reject empty files and payloads exceeding configured upload limits."""
    if size_bytes <= 0:
        raise FileSecurityError(
            message="Uploaded workbook cannot be empty.",
            code="EMPTY_FILE",
        )
    if size_bytes > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise FileSecurityError(
            message=f"File exceeds the maximum permitted size of {max_mb} MB.",
            code="FILE_TOO_LARGE",
            status_code=413,
        )


def _validate_xlsx_zip_structure(content: bytes) -> None:
    """Validate that ZIP bytes form a legitimate OpenXML (.xlsx) workbook."""
    try:
        with ZipFile(BytesIO(content)) as zf:
            names = {name.lstrip("./").lower() for name in zf.namelist()}
    except (BadZipFile, OSError, ValueError) as exc:
        raise WorkbookProcessingError(
            message="The uploaded Excel file appears to be corrupted or truncated.",
            code="WORKBOOK_CORRUPTED",
        ) from exc

    if "[content_types].xml" not in names:
        raise FileSecurityError(
            message="The uploaded ZIP archive is not a valid Excel (.xlsx) workbook.",
            code="INVALID_EXCEL_STRUCTURE",
            status_code=422,
        )

    if "xl/workbook.bin" in names and "xl/workbook.xml" not in names:
        raise FileSecurityError(
            message="Binary .xlsb workbooks are not supported. Please save the file as .xlsx or .xls.",
            code="UNSUPPORTED_WORKBOOK_FORMAT",
            status_code=422,
        )

    if "xl/workbook.xml" not in names:
        raise FileSecurityError(
            message="The uploaded archive does not contain an Excel workbook structure (xl/workbook.xml missing).",
            code="INVALID_EXCEL_STRUCTURE",
            status_code=422,
        )


def _looks_like_text_or_csv(sample: bytes) -> bool:
    if not sample or b"\x00" in sample:
        return False
    printable = sum(
        1 for b in sample if b in (9, 10, 13) or 32 <= b <= 126 or b >= 128
    )
    return (printable / len(sample)) > 0.9


def detect_excel_content_format(
    content: bytes, declared_extension: str
) -> DetectedExcelFormat:
    """Detect the true workbook format from file content rather than extension alone.

    Supports:
    - OpenXML .xlsx (ZIP container containing [Content_Types].xml + xl/workbook.xml)
    - Legacy BIFF .xls (OLE2 compound file)
    - Structured HTML-table Excel exports (e.g. UTF-16LE/UTF-8 ERP/GridView .xls exports)

    Rejects arbitrary HTML web pages, XML, CSV, arbitrary ZIPs, executables,
    encrypted OOXML packages, and unrecognized/corrupted payloads.
    """
    header = content[:32]

    # 1. ZIP container -> verify genuine OpenXML .xlsx workbook structure
    if any(header.startswith(sig) for sig in XLSX_ZIP_SIGNATURES):
        _validate_xlsx_zip_structure(content)
        mismatch_warning: Optional[str] = None
        if declared_extension != ".xlsx":
            mismatch_warning = (
                f"Extension mismatch detected: file uses '{declared_extension}', "
                "but actual content is an OpenXML (.xlsx) workbook. "
                "Processed safely using the .xlsx engine."
            )
        return DetectedExcelFormat(
            actual_format=".xlsx",
            file_extension=".xlsx",
            mismatch_warning=mismatch_warning,
        )

    # 2. OLE2 container -> check encrypted OOXML vs legacy BIFF .xls
    if header.startswith(XLS_OLE2_SIGNATURE):
        if _ENCRYPTED_PACKAGE_UTF16 in content[:131072]:
            raise WorkbookProcessingError(
                message="Workbook is password-protected or encrypted. Please remove the password and upload again.",
                code="WORKBOOK_PASSWORD_PROTECTED",
            )

        mismatch_warning = None
        if declared_extension != ".xls":
            mismatch_warning = (
                f"Extension mismatch detected: file uses '{declared_extension}', "
                "but actual content is a legacy binary (.xls) workbook. "
                "Processed safely using the .xls engine."
            )
        return DetectedExcelFormat(
            actual_format=".xls",
            file_extension=".xls",
            mismatch_warning=mismatch_warning,
        )

    # 3. Executable rejection
    if header.startswith(b"MZ") or header.startswith(b"\x7fELF"):
        raise FileSecurityError(
            message="Executable files are not permitted. Please upload a valid .xlsx or .xls Excel workbook.",
            code="INVALID_FILE_SIGNATURE",
        )

    # 4. Text / BOM-encoded markup -> distinguish legitimate HTML-table Excel exports vs arbitrary HTML/XML/CSV
    decoded = decode_text_with_bom(content)
    if decoded is not None:
        text, encoding = decoded
        stripped_lower = text[:4096].lstrip().lower()

        if _is_legitimate_html_excel_export(text):
            mismatch_warning = (
                f"Format notice: '{declared_extension}' contains an HTML-table Excel export "
                f"({encoding}) rather than binary BIFF8. Parsed safely in read-only mode with active scripts stripped."
            )
            return DetectedExcelFormat(
                actual_format=HTML_TABLE_XLS_FORMAT,
                file_extension=".html",
                mismatch_warning=mismatch_warning,
                encoding=encoding,
            )

        if (
            stripped_lower.startswith(("<!doctype", "<html", "<table", "<div", "<head", "<body"))
            or "<html" in stripped_lower[:512]
            or "<table" in stripped_lower[:512]
        ):
            raise FileSecurityError(
                message="The uploaded file contains arbitrary HTML markup rather than a valid Excel workbook or structured Excel table export.",
                code="UNSUPPORTED_WORKBOOK_FORMAT",
                status_code=422,
            )

        if stripped_lower.startswith("<?xml"):
            raise FileSecurityError(
                message="XML Spreadsheet files are not supported. Please save the file as a genuine .xlsx or .xls workbook.",
                code="UNSUPPORTED_WORKBOOK_FORMAT",
                status_code=422,
            )

        raise FileSecurityError(
            message="The uploaded file appears to be plain text or CSV rather than a valid Excel workbook.",
            code="UNSUPPORTED_WORKBOOK_FORMAT",
            status_code=422,
        )

    raise FileSecurityError(
        message="Unrecognized or corrupted Excel file content. Please upload a valid .xlsx or .xls workbook.",
        code="INVALID_FILE_SIGNATURE",
    )


def validate_excel_magic_bytes(header: bytes, extension: str) -> None:
    """Backward-compatible helper validating binary signatures against extension."""
    if extension == ".xlsx":
        if header.startswith(XLS_OLE2_SIGNATURE):
            raise FileSecurityError(
                message="This .xlsx workbook appears to be encrypted or password-protected. Please remove the password and try again.",
                code="WORKBOOK_PASSWORD_PROTECTED",
                status_code=422,
            )
        if not any(header.startswith(sig) for sig in XLSX_ZIP_SIGNATURES):
            raise FileSecurityError(
                message="File signature does not match a valid .xlsx OpenXML workbook.",
                code="INVALID_FILE_SIGNATURE",
            )
    elif extension == ".xls":
        if not header.startswith(XLS_OLE2_SIGNATURE):
            raise FileSecurityError(
                message="File signature does not match a valid .xls binary workbook.",
                code="INVALID_FILE_SIGNATURE",
            )
    else:
        raise FileSecurityError(
            message=f"Cannot verify signature for unsupported extension '{extension}'.",
            code="UNSUPPORTED_FILE_TYPE",
        )


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 digest for auditability and integrity verification."""
    return hashlib.sha256(content).hexdigest()


@contextmanager
def secure_temp_workspace(base_dir: Path) -> Iterator[Path]:
    """Create an isolated temporary directory that is always cleaned up on exit."""
    base_dir.mkdir(parents=True, exist_ok=True)
    workspace_dir = base_dir / f"job_{uuid.uuid4().hex}"
    workspace_dir.mkdir(parents=True, exist_ok=False)
    try:
        try:
            os.chmod(workspace_dir, 0o700)
        except OSError:
            pass
        yield workspace_dir
    finally:
        shutil.rmtree(workspace_dir, ignore_errors=True)
        logger.debug("Cleaned up temporary workspace: %s", workspace_dir.name)


def cleanup_expired_temp_files(base_dir: Path, ttl_seconds: int) -> int:
    """Purge stale temporary workspaces older than ttl_seconds."""
    if not base_dir.exists():
        return 0

    now = time.time()
    removed_count = 0
    for entry in base_dir.iterdir():
        if not (entry.name.startswith("job_") or entry.name.startswith("ws_")):
            continue
        try:
            age_seconds = now - entry.stat().st_mtime
            if age_seconds > ttl_seconds:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
                removed_count += 1
        except OSError as exc:
            logger.warning("Failed to inspect/purge temp entry %s: %s", entry.name, exc)

    if removed_count:
        logger.info("Purged %d expired temporary workspace(s).", removed_count)
    return removed_count
