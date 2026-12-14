# EXCELCOMPARE

**Enterprise One-Way Master-to-Secondary Excel Reconciliation Platform**

EXCELCOMPARE compares a **File A (Main / Master)** workbook against a **File B (Secondary)** workbook (`.xlsx`, binary BIFF `.xls`, or HTML-table `.xls` exports), identifies every record in File A that is missing from File B, displays sequential **`SL No.`** alongside immutable **`File A Row No.`**, supports complete row & column deletion with immediate Undo, and exports Excel, PDF, and Print reports — processing uploaded workbooks temporarily without permanently storing uploaded files or comparison results.

---

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Three.js (`TubeCursorScene`), Canvas 2D (`KineticGrid`), Lucide React
- **Backend:** Python, FastAPI, Pydantic Settings, OpenPyXL, xlrd, ReportLab
- **Processing Model:** Stateless / temporary isolated workspaces (`backend/tmp/` locally, `/tmp/` on Vercel) with automatic TTL cleanup and zero persistent database or object storage
- **Single-Platform Deployment:** Vercel (Static Vite SPA + Python FastAPI Serverless Functions)

---

## Project Structure

```text
ExcelCompare/
├── api/
│   └── index.py                  # Vercel Python FastAPI ASGI entrypoint
├── frontend/
│   └── src/
│       ├── assets/               # Brand mark SVG
│       ├── components/           # KineticGrid, TubeCursorScene, WorkbookDropzone, MissingRecordsView, ui/
│       ├── hooks/                # Theme & backend health hooks
│       ├── layouts/              # Responsive 2-item Pearl Platinum sidebar & shell
│       ├── pages/                # Dashboard, Compare Files, Print Report
│       └── services/             # Typed /api HTTP client
├── backend/
│   ├── app/
│   │   ├── api/                  # FastAPI routers (/api/health, /api/workspaces/*)
│   │   ├── comparison/           # Key normalization, auto-matcher & comparison orchestrator
│   │   ├── core/                 # Config, logging, exceptions, signature security
│   │   ├── exporters/            # OpenPyXL (.xlsx) & ReportLab (.pdf) exporters
│   │   ├── schemas/              # Pydantic request/response contracts
│   │   └── services/             # File boundary, workbook reader & temporary workspace manager
│   └── tests/                    # Pytest suite
├── docs/
│   ├── VERCEL_DEPLOYMENT.md      # Single-project Vercel deployment guide
│   ├── ARCHITECTURE.md
│   ├── API_SPECIFICATION.md
│   ├── COMPARISON_LOGIC.md
│   └── DEVELOPMENT_ROADMAP.md
├── vercel.json                   # Build config, Python function, /api/* & SPA rewrites
├── requirements.txt              # Lean Vercel production Python dependencies
└── package.json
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
