"""Tests for single-project Vercel deployment architecture, Postgres/Blob storage abstractions & end-to-end serverless persistence."""

from __future__ import annotations

from io import BytesIO
import importlib
import json
from pathlib import Path
import shutil
import sys
import types
from typing import Dict

from fastapi import FastAPI
from fastapi.testclient import TestClient
import openpyxl
import pytest

from app.core.config import Settings, normalize_database_url
from app.main import create_app
from app.storage.blob_storage import (
    StoredBlob,
    VercelPrivateBlobStorage,
    validate_vercel_private_blob_url,
)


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


class _InMemoryPrivateBlobBackend:
    """Test double simulating private Vercel Blob storage across ephemeral serverless invocations."""

    def __init__(self) -> None:
        self.objects: Dict[str, tuple[bytes, str]] = {}
        self.access_modes: list[str] = []

    @property
    def mode(self) -> str:
        return "vercel_blob"

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        clean = pathname.strip().lstrip("/")
        url = f"https://unitstore123.private.blob.vercel-storage.com/{clean}"
        self.objects[url] = (bytes(content), content_type)
        self.access_modes.append("private")
        return StoredBlob(mode=self.mode, pathname=clean, storage_ref=url)

    def get_bytes(self, storage_ref: str) -> bytes:
        if storage_ref not in self.objects:
            raise AssertionError(f"Missing private blob object: {storage_ref}")
        return self.objects[storage_ref][0]

    def delete(self, storage_ref: str) -> None:
        self.objects.pop(storage_ref, None)


def test_vercel_postgres_url_normalization_and_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        normalize_database_url("postgres://user:pass@ep-cool-pooler.us-east-1.aws.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://user:pass@ep-cool-pooler.us-east-1.aws.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host/db")
        == "postgresql+psycopg://user:pass@host/db"
    )

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "excelcompare.vercel.app")
    monkeypatch.setenv("POSTGRES_URL", "postgres://u:p@db.neon.tech/excelcompare")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_unit_test_token")

    settings = Settings(_env_file=None)
    assert settings.is_vercel is True
    assert settings.database_engine_name == "postgresql"
    assert settings.resolved_database_url.startswith("postgresql+psycopg://")
    assert settings.storage_backend_mode == "vercel_blob"
    assert settings.direct_upload_enabled is True
    assert str(settings.resolved_temp_dir).replace("\\", "/").endswith("/tmp/excelcompare_uploads")
    assert "https://excelcompare.vercel.app" in settings.cors_origins_list


def test_vercel_api_entrypoint_imports_fastapi_and_normalizes_paths(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'vercel_entry.db').as_posix()}")
    monkeypatch.setenv("TEMP_UPLOAD_DIR", str(tmp_path / "tmp"))

    import app.main as app_main_mod  # type: ignore
    import api.index as vercel_entry  # type: ignore

    importlib.reload(app_main_mod)
    vercel_entry = importlib.reload(vercel_entry)
    assert isinstance(vercel_entry.app, FastAPI)

    with TestClient(vercel_entry.app) as client:
        res_prefixed = client.get("/api/health")
        assert res_prefixed.status_code == 200
        assert res_prefixed.json()["status"] == "ok"

        # Also verify prefix normalization if an upstream rewrite strips /api
        res_stripped = client.get("/health")
        assert res_stripped.status_code == 200
        assert res_stripped.json()["status"] == "ok"


def test_private_vercel_blob_sdk_enforces_private_access_and_url_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_calls: list[tuple[str, dict]] = []

    class _FakePutResult:
        def __init__(self, pathname: str) -> None:
            self.pathname = pathname
            self.url = f"https://unitstore.private.blob.vercel-storage.com/{pathname}"

    class _FakeGetResult:
        def __init__(self, body: bytes) -> None:
            self.body = body

    fake_sync_mod = types.ModuleType("vercel.blob.sync")

    def fake_put_blob(pathname, body, **kwargs):
        captured_calls.append(("put", {"pathname": pathname, **kwargs}))
        return _FakePutResult(pathname)

    def fake_get_blob(target, **kwargs):
        captured_calls.append(("get", {"target": target, **kwargs}))
        return _FakeGetResult(b"excel-binary-payload")

    def fake_delete_blob(target, **kwargs):
        captured_calls.append(("delete", {"target": target}))

    fake_sync_mod.put_blob = fake_put_blob  # type: ignore[attr-defined]
    fake_sync_mod.get_blob = fake_get_blob  # type: ignore[attr-defined]
    fake_sync_mod.delete_blob = fake_delete_blob  # type: ignore[attr-defined]

    fake_blob_pkg = types.ModuleType("vercel.blob")
    fake_blob_pkg.sync = fake_sync_mod  # type: ignore[attr-defined]
    fake_vercel_pkg = types.ModuleType("vercel")
    fake_vercel_pkg.blob = fake_blob_pkg  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "vercel", fake_vercel_pkg)
    monkeypatch.setitem(sys.modules, "vercel.blob", fake_blob_pkg)
    monkeypatch.setitem(sys.modules, "vercel.blob.sync", fake_sync_mod)

    storage = VercelPrivateBlobStorage("vercel_blob_rw_unit_secret")
    stored = storage.put_bytes("ws_abc/wb_123.xlsx", b"abc123")
    fetched = storage.get_bytes(stored.storage_ref)
    storage.delete(stored.storage_ref)

    assert fetched == b"excel-binary-payload"
    assert stored.storage_ref.startswith("https://unitstore.private.blob.vercel-storage.com/")
    assert captured_calls[0][1]["access"] == "private"
    assert captured_calls[1][1]["access"] == "private"
    assert captured_calls[2][1]["target"] == stored.storage_ref

    assert (
        validate_vercel_private_blob_url(
            "https://store123.private.blob.vercel-storage.com/direct-uploads/Test.xlsx"
        )
        == "https://store123.private.blob.vercel-storage.com/direct-uploads/Test.xlsx"
    )
    with pytest.raises(Exception):
        validate_vercel_private_blob_url("https://store123.public.blob.vercel-storage.com/bad.xlsx")
    with pytest.raises(Exception):
        validate_vercel_private_blob_url("https://evil.example.com/workbook.xlsx")


def test_stateless_serverless_workflow_across_cold_starts_real_excel_exports_undo_and_history(
    tmp_path: Path,
) -> None:
    """Simulate Vercel serverless cold starts: wipe local /tmp between every API call,
    relying strictly on DB state + private Blob storage for upload, comparison, row/col delete/undo,
    Excel/PDF export, print payload, and comparison history.
    """
    shared_db = tmp_path / "shared_serverless.db"
    shared_blob = _InMemoryPrivateBlobBackend()

    def build_cold_app(invocation_idx: int) -> FastAPI:
        inv_tmp = tmp_path / f"ephemeral_tmp_{invocation_idx}"
        settings = Settings(
            environment="production",
            debug=False,
            log_level="WARNING",
            database_url=f"sqlite:///{shared_db.as_posix()}",
            temp_upload_dir=str(inv_tmp),
            max_upload_size_mb=25,
        )
        app = create_app(settings=settings)
        # Swap private Blob backend onto the cold-started WorkspaceService.
        app.state.blob_storage = shared_blob
        app.state.workspace_service._blob_storage = shared_blob
        return app

    # 1. Cold Invocation #1: Create workspace + upload File A (.xls HTML-table) & File B (.xlsx) via direct private Blob flow
    with TestClient(build_cold_app(1)) as c1:
        ws_id = c1.post("/api/workspaces").json()["workspace_id"]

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

        # Direct client blob staging + /from-blob registration for File A
        staged_direct = shared_blob.put_bytes(
            "direct-uploads/DailySaleRegister (23).xls", file_a_bytes
        )
        res_a = c1.post(
            f"/api/workspaces/{ws_id}/workbooks/from-blob",
            json={
                "slot": "file_a",
                "blob_url": staged_direct.storage_ref,
                "original_filename": "DailySaleRegister (23).xls",
                "size_bytes": len(file_a_bytes),
            },
        )
        assert res_a.status_code == 201, res_a.text
        assert res_a.json()["detected_format"] == "html_table_xls"
        # Direct staging blob must be purged once canonical private workspace blob is saved
        assert staged_direct.storage_ref not in shared_blob.objects

        res_b = c1.post(
            f"/api/workspaces/{ws_id}/workbooks",
            data={"slot": "file_b"},
            files={"file": ("December.xlsx", file_b_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert res_b.status_code == 201, res_b.text

    # Wipe Invocation #1 ephemeral /tmp completely
    shutil.rmtree(tmp_path / "ephemeral_tmp_1", ignore_errors=True)

    # 2. Cold Invocation #2: Auto-compare from private Blob + Postgres DB metadata
    with TestClient(build_cold_app(2)) as c2:
        cmp_res = c2.post(f"/api/workspaces/{ws_id}/auto-compare")
        assert cmp_res.status_code == 200, cmp_res.text
        cmp_body = cmp_res.json()
        assert cmp_body["status"] == "completed"
        cmp_id = cmp_body["comparison"]["comparison_id"]
        assert cmp_body["comparison"]["summary"]["missing_records"] == 2

        rows_res = c2.get(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results?classification=MISSING"
        )
        assert rows_res.status_code == 200
        items = rows_res.json()["items"]
        assert [(i["sl_no"], i["file_a_row"], i["original_key_display"]) for i in items] == [
            (1, 3, "001003"),
            (2, 4, "001007"),
        ]
        first_result_id = items[0]["result_id"]

    shutil.rmtree(tmp_path / "ephemeral_tmp_2", ignore_errors=True)

    # 3. Cold Invocation #3: Delete Row, Delete Column, Undo Column, Undo Row, Export XLSX + PDF + Print, check History
    with TestClient(build_cold_app(3)) as c3:
        del_row = c3.delete(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{first_result_id}"
        )
        assert del_row.status_code == 200
        assert del_row.json()["summary"]["missing_records"] == 1

        del_col = c3.delete(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns?column_name=Card%20Type"
        )
        assert del_col.status_code == 200
        assert "Card Type" not in del_col.json()["columns"]

        # Verify History synced after delete
        hist_after_del = c3.get("/api/comparisons/history").json()["items"]
        assert len(hist_after_del) == 1
        assert hist_after_del[0]["missing_records_count"] == 1

        # Undo Column & Undo Row across state persistence
        undo_col = c3.post(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/columns/restore?column_name=Card%20Type"
        )
        assert undo_col.status_code == 200
        assert "Card Type" in undo_col.json()["columns"]

        undo_row = c3.post(
            f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/results/{first_result_id}/restore"
        )
        assert undo_row.status_code == 200
        assert undo_row.json()["summary"]["missing_records"] == 2

        xlsx_res = c3.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/xlsx")
        assert xlsx_res.status_code == 200
        wb = openpyxl.load_workbook(BytesIO(xlsx_res.content))
        sheet = wb.active
        headers = [cell.value for cell in sheet[1]]
        assert headers[:5] == ["SL No.", "File A Row No.", "RC Number", "Owner", "Card Type"]

        pdf_res = c3.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF-")

        print_res = c3.get(f"/api/workspaces/{ws_id}/comparisons/{cmp_id}/export/print-data")
        assert print_res.status_code == 200
        assert print_res.json()["total_matching_records"] == 2

        hist_final = c3.get("/api/comparisons/history").json()["items"]
        assert hist_final[0]["missing_records_count"] == 2
        assert all(mode == "private" for mode in shared_blob.access_modes)


def test_vercel_config_files_are_valid() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    vercel_cfg = json.loads((repo_root / "vercel.json").read_text(encoding="utf-8"))
    assert "framework" in vercel_cfg and vercel_cfg["framework"] is None
    assert vercel_cfg["buildCommand"] == "cd frontend && npm ci && npm run build"
    assert vercel_cfg["outputDirectory"] == "frontend/dist"
    assert "api/index.py" in vercel_cfg["functions"]
    assert "api/blob_upload.mjs" in vercel_cfg["functions"]
    assert any(
        r["source"] == "/api/blob/upload" and r["destination"] == "/api/blob_upload.mjs"
        for r in vercel_cfg["rewrites"]
    )
    assert any(
        r["source"] == "/api/(.*)" and r["destination"] == "/api/index.py"
        for r in vercel_cfg["rewrites"]
    )
    assert any(r["destination"] == "/index.html" for r in vercel_cfg["rewrites"])
    reqs = (repo_root / "requirements.txt").read_text(encoding="utf-8")
    assert "vercel-blob" in reqs
    assert "psycopg[binary]" in reqs
    assert "pandas" not in reqs.lower()
