"""Comprehensive Phase 2 & 2.1 tests for workspace, real XLS/XLSX inspection, format mismatch, preview, and config."""

from io import BytesIO
import json
import logging
import os
from pathlib import Path
import time
from zipfile import ZipFile

from fastapi.testclient import TestClient
import openpyxl
import pytest

from app.core.config import Settings
from app.core.security import XLS_OLE2_SIGNATURE, cleanup_expired_temp_files
from tests.biff8_fixture import build_biff8_xls_bytes


def _build_xlsx_bytes(
    sheets_spec: dict[str, list[list[object]]],
    number_formats: dict[tuple[str, int, int], str] | None = None,
) -> bytes:
    wb = openpyxl.Workbook()
    first = True
    for sheet_name, rows in sheets_spec.items():
        ws = wb.active if first else wb.create_sheet(title=sheet_name)
        ws.title = sheet_name
        first = False
        for r_idx, row in enumerate(rows, start=1):
            for c_idx, val in enumerate(row, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                if number_formats and (sheet_name, r_idx, c_idx) in number_formats:
                    cell.number_format = number_formats[(sheet_name, r_idx, c_idx)]
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def _create_workspace(client: TestClient) -> str:
    res = client.post("/api/workspaces")
    assert res.status_code == 201
    data = res.json()
    assert data["workspace_id"].startswith("ws_")
    assert ":\\" not in json.dumps(data)
    assert "/tmp" not in json.dumps(data)
    return data["workspace_id"]


def test_genuine_xlsx_upload_multi_sheet_leading_zeros_and_preview(
    client: TestClient,
) -> None:
    ws_id = _create_workspace(client)

    nov_bytes = _build_xlsx_bytes(
        {
            "Vehicle Records": [
                ["RC Number", "Employee Code", "Owner Name", "Vehicle Type"],
                ["001234", 42, "Rahul", "Sedan"],
                [None, None, None, None],  # Blank row should be skipped
                ["KA01AB0099", 7, "Priya Nair", "SUV"],
                ["009876", 105, "Arjun Rao", "Hatchback"],
            ],
            "Empty Sheet": [],
        },
        number_formats={
            ("Vehicle Records", 2, 2): "00000",
            ("Vehicle Records", 4, 2): "00000",
        },
    )

    upload_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={
            "file": (
                "November.xlsx",
                nov_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload_res.status_code == 201
    wb_meta = upload_res.json()
    wb_id = wb_meta["workbook_id"]
    assert wb_meta["slot"] == "file_a"
    assert wb_meta["extension"] == ".xlsx"
    assert wb_meta["declared_extension"] == ".xlsx"
    assert wb_meta["detected_format"] == ".xlsx"
    assert wb_meta["warnings"] == []
    assert wb_meta["sheet_count"] == 2
    assert wb_meta["sheets"][0]["name"] == "Vehicle Records"
    assert wb_meta["sheets"][0]["row_count"] == 3
    assert wb_meta["sheets"][1]["name"] == "Empty Sheet"
    assert wb_meta["sheets"][1]["is_empty"] is True

    sheets_res = client.get(f"/api/workspaces/{ws_id}/workbooks/{wb_id}/sheets")
    assert sheets_res.status_code == 200
    assert len(sheets_res.json()["sheets"]) == 2

    prev_res = client.get(
        f"/api/workspaces/{ws_id}/workbooks/{wb_id}/preview",
        params={"sheet_name": "Vehicle Records", "page": 1, "page_size": 2},
    )
    assert prev_res.status_code == 200
    preview = prev_res.json()
    assert preview["total_records"] == 3
    assert preview["total_pages"] == 2
    assert len(preview["rows"]) == 2
    assert preview["rows"][0]["cells"]["RC Number"] == "001234"
    assert preview["rows"][0]["cells"]["Employee Code"] == "00042"
    assert preview["rows"][1]["row_number"] == 4

    search_res = client.get(
        f"/api/workspaces/{ws_id}/workbooks/{wb_id}/preview",
        params={"sheet_name": "Vehicle Records", "search": "arjun"},
    )
    assert search_res.status_code == 200
    assert search_res.json()["filtered_records"] == 1
    assert search_res.json()["rows"][0]["cells"]["RC Number"] == "009876"


def test_genuine_biff8_xls_upload_inspection_and_preview(client: TestClient) -> None:
    """Verify real binary BIFF8 .xls parsing via installed xlrd without mocks."""
    ws_id = _create_workspace(client)

    real_xls_bytes = build_biff8_xls_bytes(
        [
            (
                "DailySales",
                [
                    ["RC Number", "Invoice No", "Amount", "Amount"],
                    ["001234", "INV-101", 1500.5, 42],
                    [None, None, None, None],  # Blank row
                    ["009876", "INV-102", 200, 10],
                ],
            ),
            (
                "Summary",
                [
                    ["Metric", "Total"],
                    ["RowCount", 2],
                ],
            ),
        ]
    )

    res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={
            "file": (
                "DailySaleRegister_Genuine.xls",
                real_xls_bytes,
                "application/vnd.ms-excel",
            )
        },
    )
    assert res.status_code == 201
    data = res.json()
    wb_id = data["workbook_id"]
    assert data["extension"] == ".xls"
    assert data["detected_format"] == ".xls"
    assert data["warnings"] == []
    assert data["sheet_count"] == 2
    assert data["sheets"][0]["name"] == "DailySales"
    assert data["sheets"][0]["row_count"] == 2
    assert data["sheets"][0]["has_duplicate_headers"] is True
    assert data["sheets"][0]["duplicate_header_names"] == ["Amount"]
    assert data["sheets"][1]["name"] == "Summary"
    assert data["sheets"][1]["row_count"] == 1

    prev = client.get(
        f"/api/workspaces/{ws_id}/workbooks/{wb_id}/preview",
        params={"sheet_name": "DailySales"},
    )
    assert prev.status_code == 200
    rows = prev.json()["rows"]
    assert len(rows) == 2
    assert rows[0]["cells"]["RC Number"] == "001234"
    assert rows[0]["cells"]["Amount"] == "1500.5"
    assert rows[0]["cells"]["Amount (2)"] == "42"
    assert rows[1]["row_number"] == 4
    assert rows[1]["cells"]["RC Number"] == "009876"


def test_xlsx_content_with_xls_extension_processed_with_warning(
    client: TestClient,
) -> None:
    """Real-world ERP case: DailySaleRegister (23).xls containing OpenXML .xlsx bytes."""
    ws_id = _create_workspace(client)
    xlsx_bytes = _build_xlsx_bytes(
        {
            "Register": [
                ["Bill No", "Customer", "Net Total"],
                ["000789", "Asha Traders", 12500],
            ]
        }
    )

    res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("DailySaleRegister (23).xls", xlsx_bytes, "application/vnd.ms-excel")},
    )
    assert res.status_code == 201
    meta = res.json()
    assert "DailySaleRegister" in meta["original_filename"]
    assert meta["original_filename"].endswith(".xls")
    assert meta["declared_extension"] == ".xls"
    assert meta["detected_format"] == ".xlsx"
    assert meta["extension"] == ".xlsx"
    assert any("Extension mismatch" in w for w in meta["warnings"])

    prev = client.get(f"/api/workspaces/{ws_id}/workbooks/{meta['workbook_id']}/preview")
    assert prev.status_code == 200
    assert prev.json()["rows"][0]["cells"]["Bill No"] == "000789"


def test_xls_content_with_xlsx_extension_processed_with_warning(
    client: TestClient,
) -> None:
    """Binary BIFF8 .xls saved with a .xlsx extension."""
    ws_id = _create_workspace(client)
    xls_bytes = build_biff8_xls_bytes(
        [("Ledger", [["Voucher ID", "Amount"], ["000456", 990]])]
    )

    res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={
            "file": (
                "DailySaleRegister_24.xlsx",
                xls_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 201
    meta = res.json()
    assert meta["original_filename"] == "DailySaleRegister_24.xlsx"
    assert meta["declared_extension"] == ".xlsx"
    assert meta["detected_format"] == ".xls"
    assert meta["extension"] == ".xls"
    assert any("Extension mismatch" in w for w in meta["warnings"])

    prev = client.get(f"/api/workspaces/{ws_id}/workbooks/{meta['workbook_id']}/preview")
    assert prev.status_code == 200
    assert prev.json()["rows"][0]["cells"]["Voucher ID"] == "000456"


def test_rejects_invalid_renamed_arbitrary_zip_corrupted_password_and_oversized(
    client: TestClient, test_settings: Settings
) -> None:
    ws_id = _create_workspace(client)

    # 1. Invalid renamed HTML masquerading as .xls
    html_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("report.xls", b"<html><table><tr><td>Hi</td></tr></table></html>", "application/vnd.ms-excel")},
    )
    assert html_res.status_code == 422
    assert html_res.json()["code"] == "UNSUPPORTED_WORKBOOK_FORMAT"

    # 2. Arbitrary ZIP renamed to .xlsx
    zip_buf = BytesIO()
    with ZipFile(zip_buf, "w") as zf:
        zf.writestr("random.txt", "just a zip archive")
    zip_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("archive.xlsx", zip_buf.getvalue(), "application/octet-stream")},
    )
    assert zip_res.status_code == 422
    assert zip_res.json()["code"] == "INVALID_EXCEL_STRUCTURE"

    # 3. Corrupted .xlsx (ZIP magic bytes but truncated/invalid archive)
    corrupt_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("corrupt.xlsx", b"PK\x03\x04not_a_real_zip", "application/octet-stream")},
    )
    assert corrupt_res.status_code == 422
    assert corrupt_res.json()["code"] == "WORKBOOK_CORRUPTED"

    # 4. Password-protected OOXML workbook (OLE2 + EncryptedPackage marker)
    encrypted_payload = (
        XLS_OLE2_SIGNATURE
        + b"\x00" * 128
        + b"E\x00n\x00c\x00r\x00y\x00p\x00t\x00e\x00d\x00P\x00a\x00c\x00k\x00a\x00g\x00e"
        + b"\x00" * 64
    )
    encrypted_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("locked.xlsx", encrypted_payload, "application/octet-stream")},
    )
    assert encrypted_res.status_code == 422
    assert encrypted_res.json()["code"] == "WORKBOOK_PASSWORD_PROTECTED"

    # 5. Oversized upload
    oversized = b"PK\x03\x04" + b"0" * (test_settings.max_upload_size_bytes + 1)
    big_res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("big.xlsx", oversized, "application/octet-stream")},
    )
    assert big_res.status_code == 413
    assert big_res.json()["code"] == "FILE_TOO_LARGE"


def test_duplicate_and_missing_headers_detection(client: TestClient) -> None:
    ws_id = _create_workspace(client)
    wb_bytes = _build_xlsx_bytes(
        {
            "Messy": [
                ["RC Number", "Amount", None, "Amount"],
                ["KA01AB1234", 500, "Note", 700],
            ]
        }
    )

    res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("messy.xlsx", wb_bytes, "application/octet-stream")},
    )
    assert res.status_code == 201
    sheet = res.json()["sheets"][0]
    assert sheet["has_duplicate_headers"] is True
    assert sheet["has_missing_headers"] is True
    assert "Amount" in sheet["duplicate_header_names"]
    keys = [h["key"] for h in sheet["headers"]]
    assert keys == ["RC Number", "Amount", "Unnamed_Col_3", "Amount (2)"]


def test_column_mapping_suggestions_composite_key_and_delete(client: TestClient) -> None:
    ws_id = _create_workspace(client)

    nov_bytes = _build_xlsx_bytes(
        {
            "NovData": [
                ["RC Number", "Chassis Number", "Owner Name", "Vehicle Type"],
                ["001234", "CH991", "Rahul", "Sedan"],
            ]
        }
    )
    dec_bytes = _build_xlsx_bytes(
        {
            "DecData": [
                ["RC_Number", "Chassis Number", "Customer Name", "Vehicle Category"],
                ["001234", "CH991", "Rahul Kumar", "SUV"],
            ]
        }
    )

    res_a = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("nov.xlsx", nov_bytes, "application/octet-stream")},
    )
    res_b = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("dec.xlsx", dec_bytes, "application/octet-stream")},
    )
    assert res_a.status_code == 201
    assert res_b.status_code == 201
    wb_a_id = res_a.json()["workbook_id"]

    sug_res = client.get(
        f"/api/workspaces/{ws_id}/mapping-suggestions",
        params={"sheet_a": "NovData", "sheet_b": "DecData"},
    )
    assert sug_res.status_code == 200
    sug_data = sug_res.json()
    by_src = {s["source_column"]: s for s in sug_data["suggestions"]}
    assert by_src["Chassis Number"]["confidence"] == "exact_normalized"
    assert by_src["Chassis Number"]["requires_confirmation"] is False
    assert by_src["Owner Name"]["requires_confirmation"] is True

    bad_cfg = client.post(
        f"/api/workspaces/{ws_id}/configuration",
        json={
            "file_a_sheet": "NovData",
            "file_b_sheet": "DecData",
            "identifier_mode": "composite",
            "identifier_columns": ["RC Number"],
            "column_mappings": [
                {
                    "source_column": "RC Number",
                    "target_column": "RC_Number",
                    "is_identifier": True,
                    "compare_values": False,
                }
            ],
            "compared_fields": [],
        },
    )
    assert bad_cfg.status_code == 422

    good_cfg = client.post(
        f"/api/workspaces/{ws_id}/configuration",
        json={
            "file_a_sheet": "NovData",
            "file_b_sheet": "DecData",
            "identifier_mode": "composite",
            "identifier_columns": ["RC Number", "Chassis Number"],
            "column_mappings": [
                {
                    "source_column": "RC Number",
                    "target_column": "RC_Number",
                    "is_identifier": True,
                    "compare_values": False,
                },
                {
                    "source_column": "Chassis Number",
                    "target_column": "Chassis Number",
                    "is_identifier": True,
                    "compare_values": False,
                },
                {
                    "source_column": "Owner Name",
                    "target_column": "Customer Name",
                    "is_identifier": False,
                    "compare_values": True,
                },
            ],
            "compared_fields": ["Owner Name"],
            "case_sensitive_ids": False,
            "trim_whitespace": True,
        },
    )
    assert good_cfg.status_code == 200
    assert good_cfg.json()["status"] == "valid"
    assert good_cfg.json()["ready_for_comparison"] is True

    del_res = client.delete(f"/api/workspaces/{ws_id}/workbooks/{wb_a_id}")
    assert del_res.status_code == 200
    assert del_res.json()["slot"] == "file_a"

    list_res = client.get(f"/api/workspaces/{ws_id}/workbooks")
    assert list_res.status_code == 200
    assert list_res.json()["workbooks"]["file_a"] is None
    assert list_res.json()["workbooks"]["file_b"] is not None


def test_expired_workspace_rejected_and_cleaned_up(
    client: TestClient, test_settings: Settings
) -> None:
    ws_id = _create_workspace(client)
    ws_dir = Path(test_settings.temp_upload_dir) / ws_id
    assert ws_dir.exists()

    meta_file = ws_dir / "workspace_meta.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    meta["expires_at"] = "2020-01-01T00:00:00Z"
    meta_file.write_text(json.dumps(meta), encoding="utf-8")

    expired_res = client.get(f"/api/workspaces/{ws_id}/workbooks")
    assert expired_res.status_code == 410
    assert expired_res.json()["code"] == "WORKSPACE_EXPIRED"
    assert not ws_dir.exists()

    abandoned = Path(test_settings.temp_upload_dir) / "ws_abandoned1234"
    abandoned.mkdir(parents=True)
    old_ts = time.time() - 3600
    os.utime(abandoned, (old_ts, old_ts))
    removed = cleanup_expired_temp_files(
        Path(test_settings.temp_upload_dir), ttl_seconds=900
    )
    assert removed >= 1
    assert not abandoned.exists()


def test_utf16le_html_table_xls_export_regression_and_script_stripping(
    client: TestClient,
) -> None:
    """Regression test matching exact DailySaleRegister (23)/(24).xls format:
    UTF-16LE BOM (FF FE) + <div><table ...><caption>...</caption><tr><th>...</th>...
    with trailing <script> block.
    """
    ws_id = _create_workspace(client)

    html_nov = (
        '<div>\r\n\t<table cellspacing="0" rules="all" border="1">\r\n'
        '\t\t<caption>Daily Sale Register</caption><tr>\r\n'
        '\t\t\t<th scope="col">RC Number</th><th scope="col">Owner Name</th><th scope="col">Amount</th>\r\n'
        '\t\t</tr><tr>\r\n'
        '\t\t\t<td>001234</td><td>Rahul</td><td>1500</td>\r\n'
        '\t\t</tr><tr>\r\n'
        '\t\t\t<td>009876</td><td>Priya Nair</td><td>2200</td>\r\n'
        '\t\t</tr>\r\n\t</table>\r\n</div>'
        '<script language=\'javascript\'>alert("Errorindownload:Thread was being aborted.");</script>'
    )
    payload_nov = b"\xff\xfe" + html_nov.encode("utf-16-le")

    html_dec = (
        '<div>\r\n\t<table cellspacing="0" rules="all" border="1">\r\n'
        '\t\t<caption>Daily Sale Register</caption><tr>\r\n'
        '\t\t\t<th scope="col">RC Number</th><th scope="col">Customer Name</th><th scope="col">Amount</th>\r\n'
        '\t\t</tr><tr>\r\n'
        '\t\t\t<td>001234</td><td>Rahul Kumar</td><td>1500</td>\r\n'
        '\t\t</tr>\r\n\t</table>\r\n</div>'
        '<script language=\'javascript\'>alert("Errorindownload:Thread was being aborted.");</script>'
    )
    payload_dec = b"\xff\xfe" + html_dec.encode("utf-16-le")

    res_a = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("DailySaleRegister (23).xls", payload_nov, "application/vnd.ms-excel")},
    )
    res_b = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("DailySaleRegister (24).xls", payload_dec, "application/vnd.ms-excel")},
    )

    assert res_a.status_code == 201, res_a.text
    assert res_b.status_code == 201, res_b.text

    meta_a = res_a.json()
    assert meta_a["detected_format"] == "html_table_xls"
    assert meta_a["declared_extension"] == ".xls"
    assert any("HTML-table Excel export" in w for w in meta_a["warnings"])
    assert meta_a["sheets"][0]["name"] == "Daily Sale Register"
    assert meta_a["sheets"][0]["row_count"] == 2
    assert [h["key"] for h in meta_a["sheets"][0]["headers"]] == [
        "RC Number",
        "Owner Name",
        "Amount",
    ]

    prev_a = client.get(
        f"/api/workspaces/{ws_id}/workbooks/{meta_a['workbook_id']}/preview"
    )
    assert prev_a.status_code == 200
    rows_a = prev_a.json()["rows"]
    assert rows_a[0]["cells"] == {
        "RC Number": "001234",
        "Owner Name": "Rahul",
        "Amount": "1500",
    }
    # Ensure trailing <script> content never leaked into parsed cells
    assert all("alert" not in json.dumps(r) for r in rows_a)


def test_rejects_arbitrary_html_and_logs_safe_diagnostics(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    ws_id = _create_workspace(client)
    caplog.set_level(logging.WARNING)

    secret_cell_marker = "CONFIDENTIAL_NON_TABLE_VALUE_999"
    arbitrary_html = (
        f"<!doctype html><html><body><h1>Login Required</h1><p>{secret_cell_marker}</p></body></html>"
    ).encode("utf-8")

    res = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("portal_error.xls", arbitrary_html, "text/html")},
    )
    assert res.status_code == 422
    assert res.json()["code"] == "UNSUPPORTED_WORKBOOK_FORMAT"

    diag_logs = [rec.message for rec in caplog.records if "diagnostics=" in rec.message]
    assert diag_logs
    joined = "\n".join(diag_logs)
    assert "actual_filename" in joined
    assert "first_32_bytes_hex" in joined
    assert "detected_mime_type" in joined
    assert "detected_file_signature" in joined
    assert "validation_stage" in joined
    assert secret_cell_marker not in joined

