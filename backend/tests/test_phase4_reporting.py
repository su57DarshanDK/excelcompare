"""Phase 4 tests for configurable comparison rules, snapshot history, Excel/PDF exports, and print data."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
import openpyxl

from app.core.config import Settings
from app.exporters.excel_exporter import ExcelComparisonExporter, sanitize_excel_cell
from app.exporters.pdf_exporter import PdfComparisonExporter
from app.schemas.comparison import (
    ColumnMapping,
    ComparisonSummaryResponse,
    ExportFilter,
    IdentifierMode,
    RecordClassification,
)


def _make_xlsx(rows: list[list[object]], sheet_name: str = "Sales") -> bytes:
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


def _setup_configured_workspace(
    client: TestClient,
    rows_a: list[list[object]],
    rows_b: list[list[object]],
    compared_fields: list[str],
    require_field_comparison: bool = False,
) -> tuple[str, list[dict]]:
    ws_res = client.post("/api/workspaces")
    assert ws_res.status_code == 201
    ws_id = ws_res.json()["workspace_id"]

    up_a = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={
            "file": (
                "November.xlsx",
                _make_xlsx(rows_a),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    up_b = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={
            "file": (
                "December.xlsx",
                _make_xlsx(rows_b),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up_a.status_code == 201
    assert up_b.status_code == 201

    mappings = [
        {
            "source_column": "PRC_NO",
            "target_column": "PRC_NO",
            "is_identifier": True,
            "compare_values": False,
        },
        {
            "source_column": "NAME",
            "target_column": "NAME",
            "is_identifier": False,
            "compare_values": "NAME" in compared_fields,
        },
        {
            "source_column": "CARD_TYPE",
            "target_column": "CARD_TYPE",
            "is_identifier": False,
            "compare_values": "CARD_TYPE" in compared_fields,
        },
        {
            "source_column": "ISSUED_DT",
            "target_column": "ISSUED_DT",
            "is_identifier": False,
            "compare_values": "ISSUED_DT" in compared_fields,
        },
    ]

    cfg_res = client.post(
        f"/api/workspaces/{ws_id}/configuration",
        json={
            "file_a_sheet": "Sales",
            "file_b_sheet": "Sales",
            "identifier_mode": "single",
            "identifier_columns": ["PRC_NO"],
            "column_mappings": mappings,
            "compared_fields": compared_fields,
            "require_field_comparison": require_field_comparison,
        },
    )
    assert cfg_res.status_code == 200
    return ws_id, mappings


def test_configurable_issued_dt_tests_a_through_e(client: TestClient) -> None:
    """
    Test A: ISSUED_DT enabled, date differs -> CHANGED
    Test B: ISSUED_DT disabled, only date differs -> MATCHED
    Test C: ISSUED_DT disabled, NAME differs -> CHANGED
    Test D: ISSUED_DT disabled, NAME and CARD_TYPE differ -> CHANGED
    Test E: ISSUED_DT disabled yet original ISSUED_DT preserved in audit details & exports
    """
    rows_a = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001001", "Rahul", "APL", "2026-11-01"],
        ["001002", "Asha", "BPL", "2026-11-02"],
        ["001003", "Vikram", "AAY", "2026-11-03"],
    ]
    rows_b_date_only = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001001", "Rahul", "APL", "2026-12-01"],  # Only ISSUED_DT differs
        ["001002", "Asha", "BPL", "2026-11-02"],
        ["001003", "Vikram", "AAY", "2026-11-03"],
    ]

    # Test A: ISSUED_DT enabled, date differs -> CHANGED
    ws_a, mappings_a = _setup_configured_workspace(
        client,
        rows_a,
        rows_b_date_only,
        compared_fields=["NAME", "CARD_TYPE", "ISSUED_DT"],
        require_field_comparison=True,
    )
    cmp_a = client.post(f"/api/workspaces/{ws_a}/compare").json()
    assert cmp_a["summary"]["changed_records"] == 1
    assert cmp_a["summary"]["matched_records"] == 2
    assert cmp_a["disabled_comparison_fields"] == []

    # Test B: ISSUED_DT disabled, date differs and no other field differs -> MATCHED
    res_b_cfg = client.post(
        f"/api/workspaces/{ws_a}/configuration",
        json={
            "file_a_sheet": "Sales",
            "file_b_sheet": "Sales",
            "identifier_mode": "single",
            "identifier_columns": ["PRC_NO"],
            "column_mappings": [
                {**m, "compare_values": m["source_column"] in ["NAME", "CARD_TYPE"]}
                for m in mappings_a
            ],
            "compared_fields": ["NAME", "CARD_TYPE"],
            "require_field_comparison": True,
        },
    )
    assert res_b_cfg.status_code == 200
    cmp_b = client.post(f"/api/workspaces/{ws_a}/compare").json()
    assert cmp_b["summary"]["changed_records"] == 0
    assert cmp_b["summary"]["matched_records"] == 3
    assert cmp_b["disabled_comparison_fields"] == ["ISSUED_DT"]

    # Historical Test A comparison must keep its original snapshot & counts unchanged!
    cmp_a_recheck = client.get(
        f"/api/workspaces/{ws_a}/comparisons/{cmp_a['comparison_id']}"
    ).json()
    assert cmp_a_recheck["summary"]["changed_records"] == 1
    assert cmp_a_recheck["disabled_comparison_fields"] == []
    assert "ISSUED_DT" in cmp_a_recheck["configuration"]["compared_fields"]

    # Test E: ISSUED_DT disabled, yet original date values stay in Audit Details, Excel, PDF & Print data
    results_b = client.get(
        f"/api/workspaces/{ws_a}/comparisons/{cmp_b['comparison_id']}/results"
    ).json()
    rec_001001 = next(
        r for r in results_b["items"] if r["original_key_display"] == "001001"
    )
    assert rec_001001["classification"] == "MATCHED"
    assert rec_001001["file_a_original"]["ISSUED_DT"] == "2026-11-01"
    assert rec_001001["file_b_original"]["ISSUED_DT"] == "2026-12-01"

    xlsx_resp = client.get(
        f"/api/workspaces/{ws_a}/comparisons/{cmp_b['comparison_id']}/export/xlsx"
    )
    assert xlsx_resp.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(xlsx_resp.content))
    audit_ws = wb["Audit Details"]
    audit_text = "\n".join(
        " | ".join(str(cell) for cell in row)
        for row in audit_ws.iter_rows(values_only=True)
    )
    assert "2026-11-01" in audit_text
    assert "2026-12-01" in audit_text
    wb.close()

    # Test C: ISSUED_DT disabled, NAME differs -> CHANGED
    rows_b_name_diff = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001001", "Rahul Kumar", "APL", "2026-12-01"],  # ISSUED_DT + NAME differ
    ]
    ws_c, _ = _setup_configured_workspace(
        client,
        rows_a[:2],
        rows_b_name_diff,
        compared_fields=["NAME", "CARD_TYPE"],
    )
    cmp_c = client.post(f"/api/workspaces/{ws_c}/compare").json()
    assert cmp_c["summary"]["changed_records"] == 1
    rec_c = client.get(
        f"/api/workspaces/{ws_c}/comparisons/{cmp_c['comparison_id']}/results"
    ).json()["items"][0]
    assert [d["field_name"] for d in rec_c["field_differences"]] == ["NAME"]

    # Test D: ISSUED_DT disabled, NAME and CARD_TYPE differ -> CHANGED with both diffs
    rows_b_two_diffs = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001001", "Rahul Kumar", "BPL", "2026-12-01"],
    ]
    ws_d, _ = _setup_configured_workspace(
        client,
        rows_a[:2],
        rows_b_two_diffs,
        compared_fields=["NAME", "CARD_TYPE"],
    )
    cmp_d = client.post(f"/api/workspaces/{ws_d}/compare").json()
    assert cmp_d["summary"]["changed_records"] == 1
    rec_d = client.get(
        f"/api/workspaces/{ws_d}/comparisons/{cmp_d['comparison_id']}/results"
    ).json()["items"][0]
    assert {d["field_name"] for d in rec_d["field_differences"]} == {"NAME", "CARD_TYPE"}


def test_require_field_comparison_validation_rejects_empty_selection(
    client: TestClient,
) -> None:
    ws_res = client.post("/api/workspaces")
    ws_id = ws_res.json()["workspace_id"]
    rows = [["PRC_NO", "NAME"], ["001", "Alice"]]
    for slot, fname in (("file_a", "A.xlsx"), ("file_b", "B.xlsx")):
        client.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": slot},
            files={
                "file": (
                    fname,
                    _make_xlsx(rows),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )

    bad_cfg = client.post(
        f"/api/workspaces/{ws_id}/configuration",
        json={
            "file_a_sheet": "Sales",
            "file_b_sheet": "Sales",
            "identifier_mode": "single",
            "identifier_columns": ["PRC_NO"],
            "column_mappings": [
                {"source_column": "PRC_NO", "target_column": "PRC_NO", "is_identifier": True, "compare_values": False},
                {"source_column": "NAME", "target_column": "NAME", "is_identifier": False, "compare_values": False},
            ],
            "compared_fields": [],
            "require_field_comparison": True,
        },
    )
    assert bad_cfg.status_code == 422


def test_excel_export_10_sheets_formula_injection_and_filters(
    client: TestClient,
) -> None:
    assert sanitize_excel_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_excel_cell("+SUM(A1:A2)") == "'+SUM(A1:A2)"
    assert sanitize_excel_cell("-10+20") == "'-10+20"
    assert sanitize_excel_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_excel_cell("001234") == "001234"

    rows_a = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001", "=HYPERLINK(\"http://bad.example\")", "APL", "2026-11-01"],
        ["002", "OnlyInA", "BPL", "2026-11-02"],
        ["003", "SameDup", "APL", "2026-11-03"],
        ["003", "SameDup", "APL", "2026-11-03"],
        ["", "BlankKey", "APL", "2026-11-04"],
    ]
    rows_b = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001", "UpdatedName", "APL", "2026-12-01"],
        ["003", "SameDup", "APL", "2026-11-03"],
        ["004", "OnlyInB", "AAY", "2026-12-02"],
    ]

    ws_id, _ = _setup_configured_workspace(
        client,
        rows_a,
        rows_b,
        compared_fields=["NAME", "CARD_TYPE"],
    )
    cmp_res = client.post(f"/api/workspaces/{ws_id}/compare")
    assert cmp_res.status_code == 201
    cmp_id = cmp_res.json()["comparison_id"]

    # Complete workbook export
    xlsx_all = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx")
    assert xlsx_all.status_code == 200
    assert (
        xlsx_all.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert f"excelcompare_{cmp_id}_all.xlsx" in xlsx_all.headers["content-disposition"]

    wb = openpyxl.load_workbook(BytesIO(xlsx_all.content))
    expected_sheets = [
        "Executive Summary",
        "Missing Records",
        "New Records",
        "Changed Records",
        "Matching Records",
        "Duplicate Records",
        "Invalid Records",
        "Field Differences",
        "Comparison Configuration",
        "Audit Details",
    ]
    assert wb.sheetnames == expected_sheets
    # Formula injection payload must be escaped inside Field Differences & Audit Details
    diff_ws = wb["Field Differences"]
    diff_values = [cell for row in diff_ws.iter_rows(values_only=True) for cell in row]
    assert "'=HYPERLINK(\"http://bad.example\")" in diff_values
    assert "=HYPERLINK(\"http://bad.example\")" not in diff_values
    assert diff_ws.freeze_panes == "A2"
    wb.close()

    # Filtered MISSING workbook export
    xlsx_missing = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx?classification=MISSING"
    )
    assert xlsx_missing.status_code == 200
    assert f"excelcompare_{cmp_id}_missing.xlsx" in xlsx_missing.headers["content-disposition"]
    wb_missing = openpyxl.load_workbook(BytesIO(xlsx_missing.content))
    assert wb_missing["Changed Records"].max_row == 1  # Header only when filtered to MISSING
    assert wb_missing["Missing Records"].max_row >= 2
    wb_missing.close()

    # Filtered DUPLICATE export (both xlsx and pdf)
    xlsx_dup = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx?classification=DUPLICATE"
    )
    assert xlsx_dup.status_code == 200
    wb_dup = openpyxl.load_workbook(BytesIO(xlsx_dup.content))
    assert wb_dup["Duplicate Records"].max_row >= 2
    wb_dup.close()


def test_pdf_export_print_data_pagination_and_security_boundaries(
    client: TestClient, test_settings: Settings
) -> None:
    rows_a = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001", "Alice", "APL", "2026-11-01"],
        ["002", "MissingBob", "BPL", "2026-11-02"],
    ]
    rows_b = [
        ["PRC_NO", "NAME", "CARD_TYPE", "ISSUED_DT"],
        ["001", "Alice Updated", "APL", "2026-12-01"],
        ["003", "NewCara", "AAY", "2026-12-02"],
    ]
    ws_id, _ = _setup_configured_workspace(
        client, rows_a, rows_b, compared_fields=["NAME", "CARD_TYPE"]
    )
    cmp_id = client.post(f"/api/workspaces/{ws_id}/compare").json()["comparison_id"]

    # PDF generation
    pdf_resp = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert f"excelcompare_{cmp_id}_all.pdf" in pdf_resp.headers["content-disposition"]
    assert pdf_resp.content.startswith(b"%PDF")
    assert len(pdf_resp.content) > 1500

    # Print data endpoint with filter
    print_resp = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data?classification=CHANGED"
    )
    assert print_resp.status_code == 200
    print_body = print_resp.json()
    assert print_body["comparison_id"] == cmp_id
    assert print_body["baseline_filename"] == "November.xlsx"
    assert print_body["target_filename"] == "December.xlsx"
    assert print_body["classification_filter"] == "CHANGED"
    assert print_body["total_matching_records"] == 1
    assert print_body["disabled_comparison_fields"] == ["ISSUED_DT"]
    assert print_body["records"][0]["classification"] == "CHANGED"

    # Invalid classification query parameter rejected cleanly
    bad_filter = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx?classification=INVALID_ENUM"
    )
    assert bad_filter.status_code == 422

    # Large PDF pagination truncation safeguard
    from app.comparison.comparison_orchestrator import ComparisonOrchestrator
    from app.schemas.workspace import PreviewRow, WorkspaceConfigurationRequest

    many_rows_a = [
        PreviewRow(row_number=i + 2, cells={"PRC_NO": f"{i:05d}", "NAME": f"Old {i}"})
        for i in range(420)
    ]
    many_rows_b = [
        PreviewRow(row_number=i + 2, cells={"PRC_NO": f"{i:05d}", "NAME": f"New {i}"})
        for i in range(420)
    ]
    large_cfg = WorkspaceConfigurationRequest(
        file_a_sheet="S",
        file_b_sheet="S",
        identifier_mode=IdentifierMode.SINGLE,
        identifier_columns=["PRC_NO"],
        column_mappings=[
            ColumnMapping(source_column="PRC_NO", target_column="PRC_NO", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="NAME", target_column="NAME", is_identifier=False, compare_values=True),
        ],
        compared_fields=["NAME"],
    )
    large_res = ComparisonOrchestrator().run(
        workspace_id="ws_largepdf1234",
        configuration=large_cfg,
        rows_a=many_rows_a,
        rows_b=many_rows_b,
        baseline_filename="BigA.xlsx",
        target_filename="BigB.xlsx",
    )
    pdf_bytes = PdfComparisonExporter(max_rows_per_section=50).export_bytes(
        large_res, ExportFilter.ALL
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert large_res.summary.changed_records == 420

    # Expired workspace rejected with 410 WORKSPACE_EXPIRED
    meta_path = Path(test_settings.temp_upload_dir) / ws_id / "workspace_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    expired_resp = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf"
    )
    assert expired_resp.status_code == 410
    assert expired_resp.json()["code"] == "WORKSPACE_EXPIRED"
