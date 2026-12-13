"""Comprehensive Phase 3 tests for duplicate-aware comparison engine and APIs."""

from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
import openpyxl

from app.comparison.comparison_orchestrator import ComparisonOrchestrator
from app.core.config import Settings
from app.schemas.comparison import (
    ColumnMapping,
    FieldComparisonRules,
    IdentifierMode,
    MatchingRelationship,
    RecordClassification,
)
from app.schemas.workspace import PreviewRow, WorkspaceConfigurationRequest


def _row(row_num: int, **cells: str) -> PreviewRow:
    return PreviewRow(row_number=row_num, cells=cells, empty_fields=[])


def _make_xlsx(sheets: dict[str, list[list[object]]]) -> bytes:
    wb = openpyxl.Workbook()
    first = True
    for name, rows in sheets.items():
        ws = wb.active if first else wb.create_sheet(title=name)
        ws.title = name
        first = False
        for r in rows:
            ws.append(list(r))
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_single_key_leading_zeros_punctuation_case_and_field_diffs() -> None:
    orchestrator = ComparisonOrchestrator()
    config = WorkspaceConfigurationRequest(
        file_a_sheet="Nov",
        file_b_sheet="Dec",
        identifier_mode=IdentifierMode.SINGLE,
        identifier_columns=["RC Number"],
        column_mappings=[
            ColumnMapping(source_column="RC Number", target_column="Reg No", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="Owner Name", target_column="Customer Name", is_identifier=False, compare_values=True),
            ColumnMapping(source_column="Vehicle Type", target_column="Category", is_identifier=False, compare_values=True),
            ColumnMapping(source_column="Address", target_column="City", is_identifier=False, compare_values=True),
        ],
        compared_fields=["Owner Name", "Vehicle Type", "Address"],
        case_sensitive_ids=False,
        trim_whitespace=True,
    )

    rows_a = [
        _row(2, **{"RC Number": " KA-01-AB-1234 ", "Owner Name": "Rahul", "Vehicle Type": "Car", "Address": "Bangalore"}),
        _row(3, **{"RC Number": "001234", "Owner Name": "Asha", "Vehicle Type": "Van", "Address": "Hubli"}),
        _row(4, **{"RC Number": "1234", "Owner Name": "Vikram", "Vehicle Type": "SUV", "Address": "Mysore"}),
        _row(5, **{"RC Number": "ONLY_NOV", "Owner Name": "MissingOwner", "Vehicle Type": "Bike", "Address": "Udupi"}),
    ]
    rows_b = [
        _row(2, **{"Reg No": "ka-01-ab-1234", "Customer Name": "Rahul Kumar", "Category": "Car", "City": "Mysore"}),
        _row(3, **{"Reg No": "001234", "Customer Name": "Asha", "Category": "Van", "City": "Hubli"}),
        _row(4, **{"Reg No": "1234", "Customer Name": "Vikram", "Category": "SUV", "City": "Mysore"}),
        _row(5, **{"Reg No": "ONLY_DEC", "Customer Name": "NewOwner", "Category": "Truck", "City": "Belgaum"}),
    ]

    result = orchestrator.run(
        workspace_id="ws_unit12345678",
        configuration=config,
        rows_a=rows_a,
        rows_b=rows_b,
    )

    assert result.summary.total_file_a_records == 4
    assert result.summary.total_file_b_records == 4
    assert result.summary.changed_records == 1
    assert result.summary.matched_records == 2
    assert result.summary.missing_records == 1
    assert result.summary.new_records == 1

    # Leading-zero key '001234' must NOT collide with '1234', and punctuation inside 'KA-01-AB-1234' is preserved
    by_key = {r.original_key_display: r for r in result.results}
    changed_rec = by_key["KA-01-AB-1234"]
    assert changed_rec.classification == RecordClassification.CHANGED
    assert len(changed_rec.field_differences) == 2
    diff_map = {d.field_name: d for d in changed_rec.field_differences}
    assert diff_map["Owner Name"].previous_value == "Rahul"
    assert diff_map["Owner Name"].current_value == "Rahul Kumar"
    assert diff_map["Address"].previous_value == "Bangalore"
    assert diff_map["Address"].current_value == "Mysore"

    assert by_key["001234"].classification == RecordClassification.MATCHED
    assert by_key["1234"].classification == RecordClassification.MATCHED
    assert by_key["ONLY_NOV"].classification == RecordClassification.MISSING
    assert by_key["ONLY_DEC"].classification == RecordClassification.NEW


def test_case_sensitive_ids_distinguishes_casing() -> None:
    orchestrator = ComparisonOrchestrator()
    config = WorkspaceConfigurationRequest(
        file_a_sheet="A",
        file_b_sheet="B",
        identifier_mode=IdentifierMode.SINGLE,
        identifier_columns=["Code"],
        column_mappings=[
            ColumnMapping(source_column="Code", target_column="Code", is_identifier=True, compare_values=False),
        ],
        compared_fields=[],
        case_sensitive_ids=True,
        trim_whitespace=True,
    )
    res = orchestrator.run(
        workspace_id="ws_case12345678",
        configuration=config,
        rows_a=[_row(2, Code="abc1")],
        rows_b=[_row(2, Code="ABC1")],
    )
    assert res.summary.missing_records == 1
    assert res.summary.new_records == 1
    assert res.summary.matched_records == 0


def test_duplicate_only_in_november_and_closest_deterministic_pairing() -> None:
    """Prompt Section 4 canonical duplicate scenario."""
    orchestrator = ComparisonOrchestrator()
    config = WorkspaceConfigurationRequest(
        file_a_sheet="November",
        file_b_sheet="December",
        identifier_mode=IdentifierMode.SINGLE,
        identifier_columns=["RC Number"],
        column_mappings=[
            ColumnMapping(source_column="RC Number", target_column="RC Number", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="Owner", target_column="Owner", is_identifier=False, compare_values=True),
        ],
        compared_fields=["Owner"],
    )

    rows_a = [
        _row(2, **{"RC Number": "KA01AB1234", "Owner": "Kumar"}),
        _row(3, **{"RC Number": "KA01AB1234", "Owner": "Rahul"}),
        _row(4, **{"RC Number": "KA01AB1235", "Owner": "Darshan"}),
    ]
    rows_b = [
        _row(2, **{"RC Number": "KA01AB1234", "Owner": "Rahul"}),
        _row(3, **{"RC Number": "KA01AB1235", "Owner": "Darshan"}),
    ]

    res1 = orchestrator.run(
        workspace_id="ws_dupnov123456",
        configuration=config,
        rows_a=rows_a,
        rows_b=rows_b,
    )
    res2 = orchestrator.run(
        workspace_id="ws_dupnov123456",
        configuration=config,
        rows_a=rows_a,
        rows_b=rows_b,
    )

    # Deterministic result IDs and ordering across repeated runs
    assert [r.result_id for r in res1.results] == [r.result_id for r in res2.results]

    assert res1.summary.matched_records == 2
    assert res1.summary.missing_records == 1
    assert res1.summary.duplicate_groups == 1
    assert res1.summary.duplicate_rows == 2

    dup_group = res1.duplicate_groups[0]
    assert dup_group.file_a_rows == [2, 3]
    assert dup_group.file_b_rows == [2]
    assert dup_group.matched_pairs_count == 1
    assert dup_group.unmatched_file_a_count == 1

    # Closest match (row 3 Rahul <-> Dec row 2 Rahul) paired as MATCHED; row 2 Kumar is MISSING
    ka_records = [r for r in res1.results if r.original_key_display == "KA01AB1234"]
    assert len(ka_records) == 2
    matched_ka = next(r for r in ka_records if r.classification == RecordClassification.MATCHED)
    missing_ka = next(r for r in ka_records if r.classification == RecordClassification.MISSING)
    assert matched_ka.file_a_row == 3
    assert matched_ka.file_b_row == 2
    assert matched_ka.duplicate_flags.is_duplicate_in_file_a is True
    assert matched_ka.matching_relationship == MatchingRelationship.MANY_TO_ONE
    assert missing_ka.file_a_row == 2
    assert missing_ka.file_a_original == {"RC Number": "KA01AB1234", "Owner": "Kumar"}
    assert missing_ka.duplicate_flags.is_duplicate is True


def test_duplicate_in_december_and_many_to_many_with_changed_fields() -> None:
    orchestrator = ComparisonOrchestrator()
    config = WorkspaceConfigurationRequest(
        file_a_sheet="Nov",
        file_b_sheet="Dec",
        identifier_mode=IdentifierMode.COMPOSITE,
        identifier_columns=["RC Number", "Chassis"],
        column_mappings=[
            ColumnMapping(source_column="RC Number", target_column="RC Number", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="Chassis", target_column="Chassis", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="Status", target_column="Status", is_identifier=False, compare_values=True),
        ],
        compared_fields=["Status"],
    )

    rows_a = [
        _row(2, **{"RC Number": "RC01", "Chassis": "CH1", "Status": "Active"}),  # 1-to-many in Dec
        _row(3, **{"RC Number": "RC02", "Chassis": "CH2", "Status": "Old1"}),    # many-to-many
        _row(4, **{"RC Number": "RC02", "Chassis": "CH2", "Status": "Same"}),
        _row(5, **{"RC Number": "", "Chassis": "CH3", "Status": "BlankKey"}),    # invalid A
    ]
    rows_b = [
        _row(2, **{"RC Number": "RC01", "Chassis": "CH1", "Status": "Active"}),
        _row(3, **{"RC Number": "RC01", "Chassis": "CH1", "Status": "Suspended"}),
        _row(4, **{"RC Number": "RC02", "Chassis": "CH2", "Status": "Same"}),
        _row(5, **{"RC Number": "RC02", "Chassis": "CH2", "Status": "Updated1"}),
        _row(6, **{"RC Number": "RC02", "Chassis": "CH2", "Status": "ExtraNew"}),
        _row(7, **{"RC Number": "   ", "Chassis": "CH4", "Status": "BlankKeyB"}), # invalid B (must NOT match row 5 A!)
    ]

    res = orchestrator.run(
        workspace_id="ws_m2m12345678",
        configuration=config,
        rows_a=rows_a,
        rows_b=rows_b,
    )

    assert res.summary.duplicate_groups == 2
    assert res.summary.matched_records == 2  # RC01 row2<->row2, RC02 row4<->row4
    assert res.summary.changed_records == 1  # RC02 row3 Old1 -> row5 Updated1
    assert res.summary.new_records == 2      # RC01 row3 Suspended, RC02 row6 ExtraNew
    assert res.summary.invalid_file_a_records == 1
    assert res.summary.invalid_file_b_records == 1
    assert res.summary.missing_records == 0

    changed = next(r for r in res.results if r.classification == RecordClassification.CHANGED)
    assert changed.matching_relationship == MatchingRelationship.MANY_TO_MANY
    assert changed.duplicate_flags.is_duplicate is True
    assert changed.field_differences[0].previous_value == "Old1"
    assert changed.field_differences[0].current_value == "Updated1"


def test_field_comparison_rules_numeric_dates_whitespace_and_blank_null() -> None:
    orchestrator = ComparisonOrchestrator()
    config = WorkspaceConfigurationRequest(
        file_a_sheet="A",
        file_b_sheet="B",
        identifier_mode=IdentifierMode.SINGLE,
        identifier_columns=["ID"],
        column_mappings=[
            ColumnMapping(source_column="ID", target_column="ID", is_identifier=True, compare_values=False),
            ColumnMapping(source_column="Amount", target_column="Amount", is_identifier=False, compare_values=True),
            ColumnMapping(source_column="RegDate", target_column="RegDate", is_identifier=False, compare_values=True),
            ColumnMapping(source_column="Note", target_column="Note", is_identifier=False, compare_values=True),
        ],
        compared_fields=["Amount", "RegDate", "Note"],
    )

    rules = FieldComparisonRules(
        trim_field_whitespace=True,
        case_sensitive_values=False,
        normalize_numeric_values=True,
        normalize_dates=True,
        treat_blank_and_null_equal=True,
    )
    res = orchestrator.run(
        workspace_id="ws_rules123456",
        configuration=config,
        rows_a=[_row(2, ID="1", Amount="1500.00", RegDate="2026-11-30", Note="  Ok ")],
        rows_b=[_row(2, ID="1", Amount="1500", RegDate="30/11/2026", Note="ok")],
        field_rules=rules,
    )
    assert res.summary.matched_records == 1
    assert res.summary.changed_records == 0
    assert "field_numeric_decimal_normalization" in res.diagnostics.normalization_rules_applied


def test_api_compare_html_table_exports_pagination_filters_and_errors(
    client: TestClient, test_settings: Settings
) -> None:
    ws_res = client.post("/api/workspaces")
    assert ws_res.status_code == 201
    ws_id = ws_res.json()["workspace_id"]

    # Attempting to compare before uploading/configuring returns 422
    premature = client.post(f"/api/workspaces/{ws_id}/compare")
    assert premature.status_code == 422
    assert premature.json()["code"] == "MISSING_WORKBOOKS"

    html_a = (
        '<div><table border="1"><caption>Sales</caption>'
        '<tr><th>RC Number</th><th>Owner</th><th>City</th></tr>'
        '<tr><td>001234</td><td>Rahul</td><td>Bangalore</td></tr>'
        '<tr><td>001234</td><td>Kumar</td><td>Bangalore</td></tr>'
        '<tr><td>005555</td><td>MissingUser</td><td>Hubli</td></tr>'
        '<tr><td></td><td>InvalidRow</td><td>Mysore</td></tr>'
        '</table></div>'
    )
    html_b = (
        '<div><table border="1"><caption>Sales</caption>'
        '<tr><th>RegNo</th><th>OwnerName</th><th>CityName</th></tr>'
        '<tr><td>001234</td><td>Rahul</td><td>Mysore</td></tr>'
        '<tr><td>009999</td><td>NewUser</td><td>Belgaum</td></tr>'
        '</table></div>'
    )

    up_a = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_a"},
        files={"file": ("DailySaleRegister (23).xls", b"\xff\xfe" + html_a.encode("utf-16-le"), "application/vnd.ms-excel")},
    )
    up_b = client.post(
        f"/api/workspaces/{ws_id}/workbooks",
        data={"slot": "file_b"},
        files={"file": ("DailySaleRegister (24).xls", b"\xff\xfe" + html_b.encode("utf-16-le"), "application/vnd.ms-excel")},
    )
    assert up_a.status_code == 201
    assert up_b.status_code == 201

    # Attempting to compare before saving configuration returns CONFIGURATION_REQUIRED
    no_cfg = client.post(f"/api/workspaces/{ws_id}/compare")
    assert no_cfg.status_code == 422
    assert no_cfg.json()["code"] == "CONFIGURATION_REQUIRED"

    cfg_res = client.post(
        f"/api/workspaces/{ws_id}/configuration",
        json={
            "file_a_sheet": "Sales",
            "file_b_sheet": "Sales",
            "identifier_mode": "single",
            "identifier_columns": ["RC Number"],
            "column_mappings": [
                {"source_column": "RC Number", "target_column": "RegNo", "is_identifier": True, "compare_values": False},
                {"source_column": "Owner", "target_column": "OwnerName", "is_identifier": False, "compare_values": True},
                {"source_column": "City", "target_column": "CityName", "is_identifier": False, "compare_values": True},
            ],
            "compared_fields": ["Owner", "City"],
        },
    )
    assert cfg_res.status_code == 200

    cmp_res = client.post(f"/api/workspaces/{ws_id}/compare")
    assert cmp_res.status_code == 201
    cmp_body = cmp_res.json()
    cmp_id = cmp_body["comparison_id"]
    assert cmp_body["summary"]["changed_records"] == 1
    assert cmp_body["summary"]["missing_records"] == 2  # Kumar (dup excess) + 005555
    assert cmp_body["summary"]["new_records"] == 1      # 009999
    assert cmp_body["summary"]["invalid_file_a_records"] == 1
    assert cmp_body["summary"]["duplicate_groups"] == 1

    # Summary endpoint
    sum_res = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}")
    assert sum_res.status_code == 200
    assert sum_res.json()["comparison_id"] == cmp_id

    # Paginated + filtered results
    res_dup = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results",
        params={"duplicate_only": True, "page": 1, "page_size": 10},
    )
    assert res_dup.status_code == 200
    assert res_dup.json()["filtered_items"] == 2

    res_search = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results",
        params={"classification": "MISSING", "search": "MissingUser"},
    )
    assert res_search.status_code == 200
    assert res_search.json()["filtered_items"] == 1
    target_result_id = res_search.json()["items"][0]["result_id"]

    # Individual audit detail endpoint
    detail_res = client.get(
        f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{target_result_id}"
    )
    assert detail_res.status_code == 200
    assert detail_res.json()["file_a_sheet"] == "Sales"
    assert detail_res.json()["file_a_row"] == 4
    assert detail_res.json()["file_a_original"]["Owner"] == "MissingUser"

    # Expired workspace check
    ws_dir = Path(test_settings.temp_upload_dir) / ws_id
    meta_path = ws_dir / "workspace_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["expires_at"] = "2020-01-01T00:00:00Z"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    expired = client.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}")
    assert expired.status_code == 410
    assert expired.json()["code"] == "WORKSPACE_EXPIRED"
