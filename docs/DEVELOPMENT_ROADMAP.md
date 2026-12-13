# EXCELCOMPARE — Development Roadmap

## Phase 1: Project Foundation, Architecture & Initial Setup (Current)
- Monorepo folder structure (`frontend/`, `backend/`, `docs/`).
- FastAPI core: typed config (`pydantic-settings`), structured logging with `X-Request-ID`, global error envelope, CORS, SQLite engine & `comparison_jobs` metadata schema, `GET /api/health`.
- Security & privacy boundaries: `.xlsx`/`.xls` extension allowlist, magic-byte signature verification, upload size limits, read-only intake, isolated temporary workspace with automatic TTL cleanup.
- Premium React + TypeScript + Tailwind SaaS dashboard with 5 navigation views, light/dark themes, honest empty states, Recharts scaffold, and print stylesheet foundation.
- Verification tests for config, app initialization, health endpoint, security boundaries, frontend build, and connectivity.

## Phase 2: Workbook Parsing & Core Comparison Engine
- Sheet selection and column header inspection endpoints (`openpyxl` for `.xlsx`, `xlrd`/pandas for `.xls`).
- Interactive Column Mapping & Single/Composite Identifier builder UI.
- Full comparison engine implementing all 6 audit classifications (Missing, New, Matched, Duplicate IDs, Blank/Invalid IDs, Field-Level Changes).
- SQLite persistence of comparison runs and summary metrics.
- Comprehensive unit & integration test suite with real sample Excel fixtures.

## Phase 3: Interactive Audit Results Explorer & Filtering
- Tabbed discrepancy explorer UI (Matched/Changed side-by-side diffs, Missing, New, Duplicate IDs, Invalid IDs).
- Search, column filtering, pagination, and interactive Recharts analytics populated from real comparison results.
- Comparison History view connected to SQLite endpoints.

## Phase 4: Multi-Format Reporting & Print Engine
- OpenPyXL multi-sheet styled Excel comparison workbook exporter.
- ReportLab formatted PDF comparison report exporter.
- Full print-ready comparison report view utilizing the CSS print stylesheet.
- End-to-end export verification and performance hardening for large workbooks.
