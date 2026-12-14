"""Tests for stateless Vercel serverless compatibility & cross-invocation safety."""

from __future__ import annotations

from io import BytesIO
import importlib
import json
from pathlib import Path
import shutil
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient
import openpyxl
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app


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


def _make_utf16_html_xls(caption: str, rows: list[list[str]]) -> bytes:
    header_cells = "".join(f'<th scope="col">{col}</th>' for col in rows[0])
    body_rows = ""
    for row in rows[1:]:
        tds = "".join(f"<td>{cell}</td>" for cell in row)
        body_rows += f"\r\n\t\t<tr>{tds}</tr>"
    html = (
        f'<div>\r\n\t<table cellspacing="0" rules="all" border="1">\r\n'
        f"\t\t<caption>{caption}</caption><tr>\r\n"
        f"\t\t\t{header_cells}\r\n\t\t</tr>{body_rows}\r\n\t</table>\r\n</div>"
    )
    return b"\xff\xfe" + html.encode("utf-16-le")


def test_vercel_enforces_4mb_payload_limits_and_never_advertises_25mb(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "25")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "excelcompare.vercel.app")

    settings = Settings(_env_file=None)
    assert settings.is_vercel is True
    assert settings.storage_backend_mode == "stateless_memory"
    assert settings.effective_max_upload_size_mb == 4
    assert settings.effective_max_combined_upload_size_mb == 4
    assert settings.max_upload_size_bytes == 4 * 1024 * 1024
    assert settings.max_combined_upload_size_bytes == 4 * 1024 * 1024
    assert str(settings.resolved_temp_dir).replace("\\", "/").endswith("/tmp/excelcompare_uploads")
    assert "https://excelcompare.vercel.app" in settings.cors_origins_list


def test_vercel_api_entrypoint_reports_4mb_policy_without_db_or_blob(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "vercel_tmp"))

    import app.core.config as cfg_mod  # type: ignore
    import app.main as app_main_mod  # type: ignore
    import api.index as vercel_entry  # type: ignore

    get_settings.cache_clear()
    importlib.reload(cfg_mod)
    importlib.reload(app_main_mod)
    vercel_entry = importlib.reload(vercel_entry)
    assert isinstance(vercel_entry.app, FastAPI)

    try:
        with TestClient(vercel_entry.app) as client:
            res_prefixed = client.get("/api/health")
            assert res_prefixed.status_code == 200
            body = res_prefixed.json()
            assert body["status"] == "ok"
            assert "database" not in body
            assert body["storage"]["mode"] == "stateless_memory"
            assert body["storage"]["temporary_only"] is True
            assert body["upload_policy"]["max_upload_size_mb"] == 4
            assert body["upload_policy"]["max_combined_upload_size_mb"] == 4

            # Verify prefix normalization if an upstream rewrite strips /api
            res_stripped = client.get("/health")
            assert res_stripped.status_code == 200
            assert res_stripped.json()["status"] == "ok"
            assert client.get("/api/comparisons/history").status_code == 404
    finally:
        monkeypatch.delenv("VERCEL", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "restore_tmp"))
        get_settings.cache_clear()
        importlib.reload(cfg_mod)
        importlib.reload(app_main_mod)
        importlib.reload(vercel_entry)


def test_genuinely_stateless_workflow_across_isolated_vercel_cold_starts(
    tmp_path: Path,
) -> None:
    """Every step runs against a brand-new FastAPI app with empty /tmp to guarantee
    the Vercel deployment never relies on /tmp persisting between serverless invocations.
    """

    def build_fresh_serverless_client(idx: int) -> tuple[TestClient, Path]:
        inv_tmp = tmp_path / f"cold_tmp_{idx}"
        settings = Settings(
            _env_file=None,
            vercel="1",
            environment="production",
            debug=False,
            log_level="WARNING",
            temp_upload_dir=str(inv_tmp),
        )
        return TestClient(create_app(settings=settings)), inv_tmp

    file_a_bytes = _make_utf16_html_xls(
        "Daily Sale Register",
        [
            ["RC Number", "Owner", "Card Type"],
            ["001001", "Rahul", "A"],
            ["001003", "Ravi", "B"],
            ["001007", "Arun", "C"],
        ],
    )
    file_b_bytes = _make_xlsx(
        [
            ["RC Number", "Owner", "Card Type"],
            ["001001", "Rahul", "A"],
        ]
    )

    # Invocation 1: Stateless File A inspection -> zero files retained on disk afterwards
    with build_fresh_serverless_client(1)[0] as c1:
        res_a = c1.post(
            "/api/stateless/inspect",
            data={"slot": "file_a"},
            files={"file": ("DailySaleRegister (23).xls", file_a_bytes, "application/vnd.ms-excel")},
        )
        assert res_a.status_code == 201 or res_a.status_code == 200
        assert res_a.json()["detected_format"] == "html_table_xls"
    assert list((tmp_path / "cold_tmp_1").glob("*")) == []

    # Invocation 2: Stateless File B inspection on another cold instance
    with build_fresh_serverless_client(2)[0] as c2:
        res_b = c2.post(
            "/api/stateless/inspect",
            data={"slot": "file_b"},
            files={
                "file": (
                    "December.xlsx",
                    file_b_bytes,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert res_b.status_code == 200
        assert res_b.json()["detected_format"] == ".xlsx"
    assert list((tmp_path / "cold_tmp_2").glob("*")) == []

    # Invocation 3: Stateless single-request comparison on another cold instance
    with build_fresh_serverless_client(3)[0] as c3:
        cmp_res = c3.post(
            "/api/stateless/compare",
            files={
                "file_a": ("DailySaleRegister (23).xls", file_a_bytes, "application/vnd.ms-excel"),
                "file_b": (
                    "December.xlsx",
                    file_b_bytes,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ),
            },
        )
        assert cmp_res.status_code == 200, cmp_res.text
        cmp_body = cmp_res.json()
        assert cmp_body["status"] == "completed"
        assert cmp_body["identifier_column"] == "RC Number"
        assert cmp_body["columns"] == ["RC Number", "Owner", "Card Type"]
        items = cmp_body["missing_records"]
        assert [(i["sl_no"], i["file_a_row"], i["original_key_display"]) for i in items] == [
            (1, 3, "001003"),
            (2, 4, "001007"),
        ]
    assert list((tmp_path / "cold_tmp_3").glob("*")) == []

    # Simulate browser-memory row deletion (drop row 1) + column deletion ("Card Type")
    edited_records = [items[1]]
    edited_summary = dict(cmp_body["comparison"]["summary"])
    edited_summary["missing_records"] = 1
    export_payload = {
        "comparison_id": cmp_body["comparison"]["comparison_id"],
        "workspace_id": "stateless",
        "baseline_filename": "DailySaleRegister (23).xls",
        "target_filename": "December.xlsx",
        "identifier_column": "RC Number",
        "columns": ["RC Number", "Owner"],
        "deleted_columns": ["Card Type"],
        "summary": edited_summary,
        "configuration": cmp_body["comparison"]["configuration"],
        "field_rules": cmp_body["comparison"]["field_rules"],
        "diagnostics": cmp_body["comparison"]["diagnostics"],
        "created_at": cmp_body["comparison"]["created_at"],
        "algorithm_version": cmp_body["comparison"]["algorithm_version"],
        "records": edited_records,
    }

    # Invocation 4 & 5: Stateless Excel & PDF exports on completely separate cold instances
    shutil.rmtree(tmp_path / "cold_tmp_3", ignore_errors=True)
    with build_fresh_serverless_client(4)[0] as c4:
        xlsx_res = c4.post("/api/stateless/export/xlsx", json=export_payload)
        assert xlsx_res.status_code == 200
        wb = openpyxl.load_workbook(BytesIO(xlsx_res.content))
        ws = wb["Missing Records"]
        headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
        assert headers == ["SL No.", "File A Row No.", "RC Number", "Owner"]
        assert (ws.cell(2, 1).value, ws.cell(2, 2).value, ws.cell(2, 3).value) == (
            1,
            4,
            "001007",
        )
        wb.close()

    with build_fresh_serverless_client(5)[0] as c5:
        pdf_res = c5.post("/api/stateless/export/pdf", json=export_payload)
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF-")


def test_vercel_stateless_compare_rejects_combined_payload_over_4mb(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        vercel="1",
        environment="production",
        temp_upload_dir=str(tmp_path / "cap_tmp"),
    )
    app = create_app(settings=settings)
    oversized_a = b"A" * (2 * 1024 * 1024 + 512 * 1024)
    oversized_b = b"B" * (2 * 1024 * 1024 + 512 * 1024)

    with TestClient(app) as client:
        res = client.post(
            "/api/stateless/compare",
            files={
                "file_a": ("BigA.xlsx", oversized_a, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                "file_b": ("BigB.xlsx", oversized_b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            },
        )
        assert res.status_code == 413
        assert res.json()["code"] == "COMBINED_PAYLOAD_TOO_LARGE"


def test_vercel_config_files_have_no_obsolete_db_or_blob_dependencies() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    vercel_cfg = json.loads((repo_root / "vercel.json").read_text(encoding="utf-8"))
    assert "framework" in vercel_cfg and vercel_cfg["framework"] is None
    assert vercel_cfg["buildCommand"] == "cd frontend && npm ci && npm run build"
    assert vercel_cfg["outputDirectory"] == "frontend/dist"
    assert list(vercel_cfg["functions"].keys()) == ["api/index.py"]
    assert all(
        "blob" not in r["source"].lower() and "blob" not in r["destination"].lower()
        for r in vercel_cfg["rewrites"]
    )
    assert any(
        r["source"] == "/api/(.*)" and r["destination"] == "/api/index.py"
        for r in vercel_cfg["rewrites"]
    )
    assert any(r["destination"] == "/index.html" for r in vercel_cfg["rewrites"])
    assert not (repo_root / "api" / "blob_upload.mjs").exists()

    for req_file in (repo_root / "requirements.txt", repo_root / "backend" / "requirements.txt"):
        reqs = req_file.read_text(encoding="utf-8").lower()
        assert "vercel-blob" not in reqs
        assert "psycopg" not in reqs
        assert "sqlalchemy" not in reqs
        assert "pandas" not in reqs

    for pkg_file in (repo_root / "package.json", repo_root / "frontend" / "package.json"):
        pkg = pkg_file.read_text(encoding="utf-8").lower()
        assert "@vercel/blob" not in pkg
