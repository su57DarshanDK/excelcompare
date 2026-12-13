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
