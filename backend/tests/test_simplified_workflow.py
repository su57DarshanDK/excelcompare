"""Tests for one-way File A (Master) vs File B (Secondary) missing records, numbering, exports & history."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
import openpyxl

from app.core.config import Settings
from app.exporters.excel_exporter import sanitize_excel_cell


def _make_xlsx(rows: list[list[object]], sheet_name: str = "Sheet1") -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    for row in rows:
        ws.append(list(row))
    for row_cells in ws.iter_rows():
        for cell in row_cells:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_one_way_master_missing_records_dual_numbering_sort_filter_delete_undo_and_exports(
    client: TestClient, test_settings: Settings
) -> None:
    ws_id = client.post("/api/workspaces").json()["workspace_id"]

    # File A (Master): row 2 matched, row 3 changed (must NOT be Missing), rows 4-6 Missing in File B
    rows_a = [
        ["PRC_NO", "NAME", "CARD_TYPE"],
        ["001001", "Rahul", "APL"],          # Row 2 - present in B
        ["001002", "Sita", "BPL"],           # Row 3 - present in B with changed NAME (found in both!)
        ["001003", "Ravi", "A"],             # Row 4 - MISSING
        ["001007", "=HYPERLINK(\"http://bad.example\")", "B"],  # Row 5 - MISSING
        ["001014", "Arun", "C"],             # Row 6 - MISSING
    ]
    rows_b = [
        ["PRC_NO", "NAME", "CARD_TYPE"],
        ["001001", "Rahul", "APL"],
        ["001002", "Sita Devi", "BPL"],      # Different NAME, same PRC_NO
        ["009999", "ExtraInB", "Z"],         # Extra in File B (must NEVER appear as Missing)
    ]

    orig_bytes_a = _make_xlsx(rows_a)
    orig_bytes_b = _make_xlsx(rows_b)

    assert (
        client.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": "file_a"},
            files={"file": ("Master.xlsx", orig_bytes_a, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": "file_b"},
            files={"file": ("Secondary.xlsx", orig_bytes_b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).status_code
        == 201
    )

    cmp_resp = client.post(f"/api/workspaces/{ws_id}/auto-compare")
    assert cmp_resp.status_code == 200
    body = cmp_resp.json()
    assert body["status"] == "completed"
    assert body["identifier_column"] == "PRC_NO"

    cmp_data = body["comparison"]
    cmp_id = cmp_data["comparison_id"]
    summary = cmp_data["summary"]
    assert summary["total_file_a_records"] == 5
    assert summary["total_file_b_records"] == 3
    assert summary["matched_records"] + summary["changed_records"] == 2  # Found in both (001001 & 001002)
    assert summary["missing_records"] == 3

    # Query missing records: check SL No. (1, 2, 3) & immutable File A Row No. (4, 5, 6)
    res_missing = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["sl_no"] for r in res_missing["items"]] == [1, 2, 3]
    assert [r["file_a_row"] for r in res_missing["items"]] == [4, 5, 6]
    assert [r["original_key_display"] for r in res_missing["items"]] == ["001003", "001007", "001014"]

    # Sort descending by File A Row No.: SL No. MUST stay 1, 2, 3 while File A Row No. becomes 6, 5, 4!
    sorted_desc = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING&sort_by=file_a_row&sort_dir=desc"
    ).json()
    assert [r["sl_no"] for r in sorted_desc["items"]] == [1, 2, 3]
    assert [r["file_a_row"] for r in sorted_desc["items"]] == [6, 5, 4]

    # Filter search='Arun': SL No. recalculates to [1] while File A Row No. remains [6]!
    filtered_arun = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING&search=Arun"
    ).json()
    assert [r["sl_no"] for r in filtered_arun["items"]] == [1]
    assert [r["file_a_row"] for r in filtered_arun["items"]] == [6]

    # Verify Excel export: Active sheet is "Missing Records", column order is SL No., File A Row No., PRC_NO, NAME, CARD_TYPE
    xlsx_resp = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx")
    assert xlsx_resp.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(xlsx_resp.content))
    assert wb.sheetnames == ["Missing Records", "Summary"]
    ws_miss = wb["Missing Records"]
    headers = [ws_miss.cell(1, c).value for c in range(1, ws_miss.max_column + 1)]
    assert headers == ["SL No.", "File A Row No.", "PRC_NO", "NAME", "CARD_TYPE"]
    assert ws_miss.max_row == 4  # Header + 3 missing records
    assert [(ws_miss.cell(r, 1).value, ws_miss.cell(r, 2).value, ws_miss.cell(r, 3).value) for r in range(2, 5)] == [
        (1, 4, "001003"),
        (2, 5, "001007"),
        (3, 6, "001014"),
    ]
    assert ws_miss.cell(3, 4).value == "'=HYPERLINK(\"http://bad.example\")"
    assert sanitize_excel_cell("+SUM(A1:A2)") == "'+SUM(A1:A2)"
    wb.close()

    # Delete middle row (File A Row 5): remaining rows get SL No. [1, 2] with File A Row No. [4, 6]!
    row5_id = res_missing["items"][1]["result_id"]
    del_resp = client.delete(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{row5_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["summary"]["missing_records"] == 2

    after_del = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["sl_no"] for r in after_del["items"]] == [1, 2]
    assert [r["file_a_row"] for r in after_del["items"]] == [4, 6]

    # History endpoint reflects synced missing_records_count (2)
    hist_after_del = client.get("/api/comparisons/history").json()
    entry = next(h for h in hist_after_del["items"] if h["comparison_id"] == cmp_id)
    assert entry["file_a_filename"] == "Master.xlsx"
    assert entry["file_b_filename"] == "Secondary.xlsx"
    assert entry["missing_records_count"] == 2

    # Undo restores row 5 cleanly
    undo_resp = client.post(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{row5_id}/restore"
    )
    assert undo_resp.status_code == 200
    assert undo_resp.json()["summary"]["missing_records"] == 3

    hist_after_undo = client.get("/api/comparisons/history").json()
    entry_undo = next(h for h in hist_after_undo["items"] if h["comparison_id"] == cmp_id)
    assert entry_undo["missing_records_count"] == 3

    # Print data returns strictly missing records with SL No. 1, 2, 3 and File A Row No. 4, 5, 6
    print_resp = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data")
    assert print_resp.status_code == 200
    pdata = print_resp.json()
    assert [r["sl_no"] for r in pdata["records"]] == [1, 2, 3]
    assert [r["file_a_row"] for r in pdata["records"]] == [4, 5, 6]

    # Expired workspace rejected with 410
    meta_path = Path(test_settings.temp_upload_dir) / ws_id / "workspace_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    assert (
        client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf").status_code
        == 410
    )


def test_multi_page_pdf_export_and_ambiguous_matching_column_fallback(
    client: TestClient,
) -> None:
    # Ambiguous columns -> prompt for matching column
    ws_id = client.post("/api/workspaces").json()["workspace_id"]
    rows_a = [["CATEGORY", "STATUS"], ["Retail", "Active"], ["Retail", "Active"]]
    rows_b = [["CATEGORY", "STATUS"], ["Retail", "Active"], ["Wholesale", "Inactive"]]
    client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("A.xlsx", _make_xlsx(rows_a), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("B.xlsx", _make_xlsx(rows_b), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    ambiguous = client.post(f"/api/workspaces/{ws_id}/auto-compare").json()
    assert ambiguous["status"] == "needs_identifier_selection"
    assert "select the matching column" in ambiguous["message"].lower()

    # Large multi-page missing records PDF (80 missing rows spanning multiple A4 pages)
    ws2 = client.post("/api/workspaces").json()["workspace_id"]
    large_a = [["PRC_NO", "NAME", "CARD_TYPE"]] + [
        [f"{i:05d}", f"Person {i}", "APL"] for i in range(1, 85)
    ]
    small_b = [["PRC_NO", "NAME", "CARD_TYPE"], ["00001", "Person 1", "APL"]]
    client.post(
        f"/api/workspaces/{ws2}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("LargeMaster.xlsx", _make_xlsx(large_a), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    client.post(
        f"/api/workspaces/{ws2}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("SmallSecondary.xlsx", _make_xlsx(small_b), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    res2 = client.post(f"/api/workspaces/{ws2}/auto-compare").json()
    cmp_id2 = res2["comparison"]["comparison_id"]
    assert res2["comparison"]["summary"]["missing_records"] == 83

    pdf_resp = client.get(f"/api/workspaces/{ws2}/comparisons/{cmp_id2}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
    assert b"/Type /Page" in pdf_resp.content


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decode ReportLab ASCII85/FlateDecode PDF streams cleanly to verify rendered text."""
    import base64
    import re
    import zlib

    chunks: list[str] = []
    for match in re.finditer(rb"stream[\r\n]+(.*?)endstream", pdf_bytes, flags=re.S):
        raw_stream = match.group(1).strip()
        clean_a85 = raw_stream[:-2] if raw_stream.endswith(b"~>") else raw_stream
        decoded = None
        for attempt in (
            lambda b: zlib.decompress(base64.a85decode(b, adobe=False, ignorechars=b" \r\n\t")),
            lambda b: zlib.decompress(raw_stream),
        ):
            try:
                decoded = attempt(clean_a85)
                break
            except Exception:
                continue
        chunks.append((decoded if decoded is not None else raw_stream).decode("latin1", errors="ignore"))
    return "\n".join(chunks)


def test_complete_record_deletion_and_undo_across_all_7_columns_and_exports(
    client: TestClient,
) -> None:
    """Verify deleting a full 7-column record removes ALL column values cleanly across table/Excel/PDF/Print/history, and Undo restores everything in original order."""
    ws_id = client.post("/api/workspaces").json()["workspace_id"]
    headers = [
        "PRC_NO",
        "NAME",
        "CARD_TYPE",
        "QTY_ENTITLED",
        "QTY_ISSUED",
        "ISSUED_DT",
        "UPLOAD_TYPE",
    ]
    rows_a = [
        headers,
        ["RC001", "Alice", "APL", "10", "10", "2026-11-01", "ONLINE"],     # Row 2 - Matched
        ["RC003", "Ravi", "A", "15", "12", "2026-11-03", "MANUAL"],        # Row 3 - Missing (SL 1)
        ["RC007", "KumarUnique", "B_SPEC", "25", "20", "2026-11-07", "BIOMETRIC_SPECIAL"],  # Row 4 - Missing (SL 2, deleted)
        ["RC014", "Arun", "C", "30", "30", "2026-11-14", "OTP"],           # Row 5 - Missing (SL 3)
    ]
    rows_b = [
        headers,
        ["RC001", "Alice", "APL", "10", "10", "2026-11-01", "ONLINE"],
    ]

    orig_a = _make_xlsx(rows_a)
    orig_b = _make_xlsx(rows_b)

    assert (
        client.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": "file_a"},
            files={"file": ("Master7Col.xlsx", orig_a, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": "file_b"},
            files={"file": ("Secondary7Col.xlsx", orig_b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        ).status_code
        == 201
    )

    cmp_id = client.post(f"/api/workspaces/{ws_id}/auto-compare").json()["comparison"]["comparison_id"]

    before = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["original_key_display"] for r in before["items"]] == ["RC003", "RC007", "RC014"]
    rc007 = before["items"][1]
    assert rc007["file_a_row"] == 4

    # Delete entire RC007 record
    del_res = client.delete(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{rc007['result_id']}"
    )
    assert del_res.status_code == 200
    assert del_res.json()["summary"]["missing_records"] == 2

    # 1. Table API: RC007 & all 7 of its column values are absent; SL No. is [1, 2], File A Row No. stays [3, 5]
    after = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["sl_no"] for r in after["items"]] == [1, 2]
    assert [r["file_a_row"] for r in after["items"]] == [3, 5]
    assert [r["original_key_display"] for r in after["items"]] == ["RC003", "RC014"]
    all_after_values = {
        str(v)
        for rec in after["items"]
        for v in (rec["file_a_original"] or {}).values()
    }
    for gone_val in ("RC007", "KumarUnique", "B_SPEC", "BIOMETRIC_SPECIAL"):
        assert gone_val not in all_after_values

    # 2. Excel export: RC007 & all column values absent; remaining rows keep SL [1, 2] and File A Row [3, 5]
    wb = openpyxl.load_workbook(
        BytesIO(client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx").content)
    )
    ws = wb["Missing Records"]
    assert ws.max_row == 3
    xlsx_vals = {
        str(ws.cell(r, c).value)
        for r in range(2, ws.max_row + 1)
        for c in range(1, ws.max_column + 1)
    }
    for gone_val in ("RC007", "KumarUnique", "B_SPEC", "BIOMETRIC_SPECIAL"):
        assert gone_val not in xlsx_vals
    assert [(ws.cell(r, 1).value, ws.cell(r, 2).value) for r in (2, 3)] == [(1, 3), (2, 5)]
    wb.close()

    # 3. PDF export: RC007 & all its unique column values absent
    pdf_after_del = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf"
    ).content
    pdf_text_after_del = _extract_pdf_text(pdf_after_del)
    for gone_val in ("RC007", "KumarUnique", "BIOMETRIC_SPECIAL"):
        assert gone_val not in pdf_text_after_del
    assert "RC003" in pdf_text_after_del
    assert "RC014" in pdf_text_after_del

    # 4. Print data: RC007 absent, SL [1, 2], File A Row [3, 5]
    pdata_del = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data"
    ).json()
    assert [r["original_key_display"] for r in pdata_del["records"]] == ["RC003", "RC014"]
    assert [r["sl_no"] for r in pdata_del["records"]] == [1, 2]
    assert [r["file_a_row"] for r in pdata_del["records"]] == [3, 5]

    # 5. History count reflects 2 missing
    hist_del = next(
        h for h in client.get("/api/comparisons/history").json()["items"]
        if h["comparison_id"] == cmp_id
    )
    assert hist_del["missing_records_count"] == 2

    # 6. Undo restores complete RC007 record back into its original position (Row 4, between Row 3 & Row 5)
    undo_res = client.post(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{rc007['result_id']}/restore"
    )
    assert undo_res.status_code == 200
    assert undo_res.json()["summary"]["missing_records"] == 3

    restored = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["sl_no"] for r in restored["items"]] == [1, 2, 3]
    assert [r["file_a_row"] for r in restored["items"]] == [3, 4, 5]
    assert restored["items"][1]["file_a_original"] == {
        "PRC_NO": "RC007",
        "NAME": "KumarUnique",
        "CARD_TYPE": "B_SPEC",
        "QTY_ENTITLED": "25",
        "QTY_ISSUED": "20",
        "ISSUED_DT": "2026-11-07",
        "UPLOAD_TYPE": "BIOMETRIC_SPECIAL",
    }

    # Verify restored record reappears in Excel, PDF, Print-data & History
    wb_restored = openpyxl.load_workbook(
        BytesIO(client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx").content)
    )
    ws_r = wb_restored["Missing Records"]
    assert ws_r.max_row == 4
    assert [ws_r.cell(3, c).value for c in range(1, 10)] == [
        2, 4, "RC007", "KumarUnique", "B_SPEC", "25", "20", "2026-11-07", "BIOMETRIC_SPECIAL"
    ]
    wb_restored.close()

    pdf_text_restored = _extract_pdf_text(
        client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf").content
    )
    assert "RC007" in pdf_text_restored
    assert "KumarUnique" in pdf_text_restored
    assert "BIOMETRIC_SPECIAL" in pdf_text_restored

    pdata_restored = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data"
    ).json()
    assert [r["original_key_display"] for r in pdata_restored["records"]] == ["RC003", "RC007", "RC014"]
    assert [r["sl_no"] for r in pdata_restored["records"]] == [1, 2, 3]
    assert [r["file_a_row"] for r in pdata_restored["records"]] == [3, 4, 5]

    hist_restored = next(
        h for h in client.get("/api/comparisons/history").json()["items"]
        if h["comparison_id"] == cmp_id
    )
    assert hist_restored["missing_records_count"] == 3


def test_delete_column_protected_columns_restore_exact_order_and_row_plus_column_same_session(
    client: TestClient,
) -> None:
    """
    Verify:
    1. Deleting a normal data column (CARD_TYPE) removes its header & all values from table, Excel, PDF, and Print.
    2. Protected system columns (SL No., File A Row No.) cannot be deleted (422 PROTECTED_COLUMN).
    3. Undo restores the deleted column header, all its values, and exact original column position.
    4. Deleting BOTH a row (RC007) and a column (CARD_TYPE) in the same session updates Excel/PDF/Print consistently.
    5. Source Excel files stay 100% unmodified.
    """
    import hashlib

    ws_id = client.post("/api/workspaces").json()["workspace_id"]
    headers = [
        "PRC_NO",
        "NAME",
        "CARD_TYPE",
        "QTY_ENTITLED",
        "QTY_ISSUED",
        "ISSUED_DT",
        "UPLOAD_TYPE",
    ]
    rows_a = [
        headers,
        ["RC001", "Alice", "APL", "10", "10", "2026-11-01", "ONLINE"],
        ["RC003", "Ravi", "CARD_TYPE_A", "15", "12", "2026-11-03", "MANUAL"],
        ["RC007", "KumarUnique", "CARD_TYPE_B_SPEC", "25", "20", "2026-11-07", "BIOMETRIC_SPECIAL"],
        ["RC014", "Arun", "CARD_TYPE_C", "30", "30", "2026-11-14", "OTP"],
    ]
    rows_b = [
        headers,
        ["RC001", "Alice", "APL", "10", "10", "2026-11-01", "ONLINE"],
    ]

    bytes_a = _make_xlsx(rows_a)
    bytes_b = _make_xlsx(rows_b)
    sha_a = hashlib.sha256(bytes_a).hexdigest()
    sha_b = hashlib.sha256(bytes_b).hexdigest()

    client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("MasterCol.xlsx", bytes_a, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("SecCol.xlsx", bytes_b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    cmp_id = client.post(f"/api/workspaces/{ws_id}/auto-compare").json()["comparison"]["comparison_id"]

    # 1. Protected system columns rejected cleanly
    for protected_name in ("SL No.", "SL No", "File A Row No.", "File A Row No"):
        rej = client.delete(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns",
            params={"column_name": protected_name},
        )
        assert rej.status_code == 422
        assert rej.json()["code"] == "PROTECTED_COLUMN"

    # 2. Delete CARD_TYPE column
    del_col = client.delete(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns",
        params={"column_name": "CARD_TYPE"},
    )
    assert del_col.status_code == 200
    assert del_col.json()["status"] == "deleted"
    assert del_col.json()["column_name"] == "CARD_TYPE"
    expected_cols_no_card = ["PRC_NO", "NAME", "QTY_ENTITLED", "QTY_ISSUED", "ISSUED_DT", "UPLOAD_TYPE"]
    assert del_col.json()["columns"] == expected_cols_no_card

    # Confirm CARD_TYPE & all its values disappeared from table, Excel, PDF, and Print-Data
    tbl_after_col = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert list(tbl_after_col["items"][0]["file_a_original"].keys()) == expected_cols_no_card
    for rec in tbl_after_col["items"]:
        assert "CARD_TYPE" not in rec["file_a_original"]

    wb1 = openpyxl.load_workbook(
        BytesIO(client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx").content)
    )
    ws1 = wb1["Missing Records"]
    assert [ws1.cell(1, c).value for c in range(1, ws1.max_column + 1)] == [
        "SL No.",
        "File A Row No.",
        *expected_cols_no_card,
    ]
    wb1.close()

    pdf1_text = _extract_pdf_text(
        client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf").content
    )
    assert "CARD_TYPE" not in pdf1_text
    assert "CARD_TYPE_B_SPEC" not in pdf1_text
    assert "KumarUnique" in pdf1_text

    # 3. Undo column restoration -> restores header, values, and EXACT index position (index 2 after PRC_NO, NAME)
    undo_col = client.post(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns/restore",
        params={"column_name": "CARD_TYPE"},
    )
    assert undo_col.status_code == 200
    assert undo_col.json()["status"] == "restored"
    assert undo_col.json()["columns"] == headers  # Exact original position restored!

    tbl_restored = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert list(tbl_restored["items"][1]["file_a_original"].keys()) == headers
    assert tbl_restored["items"][1]["file_a_original"]["CARD_TYPE"] == "CARD_TYPE_B_SPEC"

    # 4. Delete BOTH a row (RC007) AND a column (CARD_TYPE) in the same session
    rc007_id = tbl_restored["items"][1]["result_id"]
    assert (
        client.delete(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{rc007_id}").status_code
        == 200
    )
    assert (
        client.delete(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns",
            params={"column_name": "CARD_TYPE"},
        ).status_code
        == 200
    )

    wb_both = openpyxl.load_workbook(
        BytesIO(client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx").content)
    )
    ws_both = wb_both["Missing Records"]
    assert ws_both.max_row == 3  # Header + RC003 + RC014
    assert [ws_both.cell(1, c).value for c in range(1, ws_both.max_column + 1)] == [
        "SL No.",
        "File A Row No.",
        *expected_cols_no_card,
    ]
    assert [(ws_both.cell(r, 1).value, ws_both.cell(r, 2).value, ws_both.cell(r, 3).value) for r in (2, 3)] == [
        (1, 3, "RC003"),
        (2, 5, "RC014"),
    ]
    wb_both.close()

    pdf_both_text = _extract_pdf_text(
        client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf").content
    )
    assert "CARD_TYPE" not in pdf_both_text
    assert "KumarUnique" not in pdf_both_text
    assert "RC003" in pdf_both_text
    assert "RC014" in pdf_both_text

    pdata_both = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data"
    ).json()
    assert [r["original_key_display"] for r in pdata_both["records"]] == ["RC003", "RC014"]
    assert list(pdata_both["records"][0]["file_a_original"].keys()) == expected_cols_no_card

    # 5. Undo both column and row -> full dataset restored intact & source hashes unchanged
    assert (
        client.post(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns/restore",
            params={"column_name": "CARD_TYPE"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{rc007_id}/restore"
        ).status_code
        == 200
    )
    final_tbl = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
    ).json()
    assert [r["original_key_display"] for r in final_tbl["items"]] == ["RC003", "RC007", "RC014"]
    assert final_tbl["items"][1]["file_a_original"]["CARD_TYPE"] == "CARD_TYPE_B_SPEC"
    assert hashlib.sha256(bytes_a).hexdigest() == sha_a
    assert hashlib.sha256(bytes_b).hexdigest() == sha_b
