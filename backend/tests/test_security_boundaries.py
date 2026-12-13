"""Tests for Excel upload security boundaries, validation, and temp cleanup."""

from io import BytesIO
import os
from pathlib import Path
import time
from zipfile import ZipFile

import openpyxl
import pytest

from app.core.config import Settings
from app.core.exceptions import FileSecurityError
from app.core.security import XLS_OLE2_SIGNATURE, cleanup_expired_temp_files
from app.services.file_service import FileProcessingBoundaryService
from tests.biff8_fixture import build_biff8_xls_bytes


def _valid_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["ID", "Name"])
    ws.append(["001234", "Sample"])
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_accepts_valid_xlsx_signature_and_cleans_workspace(
    test_settings: Settings,
) -> None:
    service = FileProcessingBoundaryService(test_settings)
    valid_xlsx = _valid_xlsx_bytes()

    payload = service.validate_upload("../November Data.xlsx", valid_xlsx)
    assert payload.safe_filename == "November_Data.xlsx"
    assert payload.extension == ".xlsx"
    assert payload.declared_extension == ".xlsx"
    assert payload.warnings == []
    assert payload.size_bytes == len(valid_xlsx)
    assert len(payload.sha256_digest) == 64

    captured_paths: list[Path] = []

    def inspect_staged(staged_path: Path) -> bool:
        captured_paths.append(staged_path)
        assert staged_path.exists()
        assert staged_path.read_bytes() == valid_xlsx
        return True

    assert service.run_in_isolated_workspace(payload, inspect_staged) is True
    assert not captured_paths[0].exists()
    assert not captured_paths[0].parent.exists()


def test_accepts_valid_xls_signature(test_settings: Settings) -> None:
    service = FileProcessingBoundaryService(test_settings)
    valid_xls = build_biff8_xls_bytes([("Sheet1", [["ID"], ["001234"]])])

    payload = service.validate_upload("December.xls", valid_xls)
    assert payload.extension == ".xls"
    assert payload.declared_extension == ".xls"
    assert payload.warnings == []


def test_rejects_disallowed_extension(test_settings: Settings) -> None:
    service = FileProcessingBoundaryService(test_settings)
    with pytest.raises(FileSecurityError) as exc_info:
        service.validate_upload("malware.exe", b"MZ\x90\x00")
    assert exc_info.value.code == "UNSUPPORTED_FILE_TYPE"


def test_rejects_spoofed_html_csv_and_arbitrary_zip(test_settings: Settings) -> None:
    service = FileProcessingBoundaryService(test_settings)

    with pytest.raises(FileSecurityError) as html_exc:
        service.validate_upload("spoofed.xls", b"<html><body><table><tr><td>1</td></tr></table></body></html>")
    assert html_exc.value.code == "UNSUPPORTED_WORKBOOK_FORMAT"

    with pytest.raises(FileSecurityError) as csv_exc:
        service.validate_upload("spoofed.xlsx", b"id,name\n001,Alice\n")
    assert csv_exc.value.code == "UNSUPPORTED_WORKBOOK_FORMAT"

    zip_buf = BytesIO()
    with ZipFile(zip_buf, "w") as zf:
        zf.writestr("hello.txt", "not an excel workbook")
    with pytest.raises(FileSecurityError) as zip_exc:
        service.validate_upload("arbitrary.xlsx", zip_buf.getvalue())
    assert zip_exc.value.code == "INVALID_EXCEL_STRUCTURE"


def test_rejects_empty_and_oversized_files(test_settings: Settings) -> None:
    service = FileProcessingBoundaryService(test_settings)
    with pytest.raises(FileSecurityError) as empty_exc:
        service.validate_upload("empty.xlsx", b"")
    assert empty_exc.value.code == "EMPTY_FILE"

    oversized = b"PK\x03\x04" + b"0" * (test_settings.max_upload_size_bytes + 1)
    with pytest.raises(FileSecurityError) as size_exc:
        service.validate_upload("huge.xlsx", oversized)
    assert size_exc.value.code == "FILE_TOO_LARGE"


def test_expired_temp_workspace_cleanup(tmp_path: Path) -> None:
    stale_dir = tmp_path / "job_stale123"
    stale_dir.mkdir()
    (stale_dir / "source.xlsx").write_bytes(b"PK\x03\x04test")
    old_time = time.time() - 1200
    os.utime(stale_dir, (old_time, old_time))

    fresh_dir = tmp_path / "job_fresh456"
    fresh_dir.mkdir()

    removed = cleanup_expired_temp_files(tmp_path, ttl_seconds=900)
    assert removed == 1
    assert not stale_dir.exists()
    assert fresh_dir.exists()
