# EXCELCOMPARE

**Enterprise One-Way Master-to-Secondary Excel Reconciliation Platform**

EXCELCOMPARE compares a **File A (Main / Master)** workbook against a **File B (Secondary)** workbook (`.xlsx`, binary BIFF `.xls`, or HTML-table `.xls` exports), identifies every record in File A that is missing from File B, displays sequential **`SL No.`** alongside immutable **`File A Row No.`**, supports complete row & column deletion with immediate Undo, tracks **Comparison History**, and exports Excel, PDF, and Print reports — without ever modifying or publicly exposing original uploaded Excel workbooks.

---

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Three.js (`TubeCursorScene`), Canvas 2D (`KineticGrid`), Lucide React
- **Backend:** Python, FastAPI, Pydantic Settings, SQLAlchemy, OpenPyXL, xlrd, ReportLab
- **Database:** SQLite (local development) / PostgreSQL via Vercel Marketplace (production)
- **Private File Storage:** Local isolated temp directory (dev) / Private Vercel Blob (`access="private"`, production)
- **Single-Platform Deployment:** Vercel (Static Vite SPA + Python FastAPI Serverless Functions + Private Vercel Blob)

---

## Project Structure

```text
ExcelCompare/
├── api/
│   ├── index.py                  # Vercel Python FastAPI ASGI entrypoint
│   └── blob_upload.mjs           # Vercel Blob private direct-upload token handler (>4 MB files)
├── frontend/
│   └── src/
│       ├── assets/               # Brand mark SVG
│       ├── components/           # KineticGrid, TubeCursorScene, WorkbookDropzone, MissingRecordsView, ui/
│       ├── hooks/                # Theme & backend health hooks
│       ├── layouts/              # Responsive 3-item Pearl Platinum sidebar & shell
│       ├── pages/                # Dashboard, Compare Files, Comparison History, Print Report
│       └── services/             # Typed /api HTTP client & private Blob upload integration
├── backend/
│   ├── app/
│   │   ├── api/                  # FastAPI routers (/api/health, /api/workspaces/*, /api/comparisons/history)
│   │   ├── comparison/           # Key normalization, auto-matcher & comparison orchestrator
│   │   ├── core/                 # Config, logging, exceptions, signature security
│   │   ├── database/             # SQLite + PostgreSQL engine, session factory, health checks
│   │   ├── exporters/            # OpenPyXL (.xlsx) & ReportLab (.pdf) exporters
│   │   ├── models/               # ComparisonJob, WorkspaceSession, ComparisonArtifact ORM models
│   │   ├── schemas/              # Pydantic request/response contracts
│   │   ├── services/             # File boundary, workbook reader & persistent workspace manager
│   │   └── storage/              # Private Vercel Blob & local temp storage abstractions
│   └── tests/                    # Pytest suite
├── docs/
│   ├── VERCEL_DEPLOYMENT.md      # Single-project Vercel deployment & Marketplace setup guide
│   ├── ARCHITECTURE.md
│   ├── API_SPECIFICATION.md
│   ├── COMPARISON_LOGIC.md
│   └── DEVELOPMENT_ROADMAP.md
├── vercel.json                   # Build config, Python/Node functions, /api/* & SPA rewrites
├── requirements.txt              # Lean Vercel production Python dependencies
└── package.json                  # Root Node dependencies (@vercel/blob)
```

---

## Quick Start (Local Development)

### 1. Backend (FastAPI)

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health check: `http://127.0.0.1:8000/api/health`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Frontend UI: `http://127.0.0.1:5173`

---

## Running Tests & Builds

### Backend

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend

```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Deploying to Vercel

See the step-by-step single-project guide in [Vercel Deployment Guide](docs/VERCEL_DEPLOYMENT.md).
