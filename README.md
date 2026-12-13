# EXCELCOMPARE

**Enterprise Excel Period Comparison, Audit & Reporting Platform**

EXCELCOMPARE compares two Excel workbooks representing different reporting periods (for example, November vs. December) to accurately identify missing records, newly added records, matched records, duplicate identifiers, blank/invalid identifiers, and field-level value changes — without ever modifying or publicly exposing the original uploaded files.

> **Current Stage:** Phase 1 — Project Foundation, Architecture & Initial Setup

---

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide React
- **Backend:** Python, FastAPI, Pydantic Settings, SQLAlchemy, Pandas, OpenPyXL, xlrd
- **Database:** SQLite
- **Reporting (Target Architecture):** OpenPyXL (Excel), ReportLab (PDF), CSS Print Stylesheet

---

## Project Structure

```text
ExcelCompare/
├── frontend/
│   ├── src/
│   │   ├── assets/         # Brand SVG marks and visual assets
│   │   ├── components/     # Feature components and ui/ primitives
│   │   ├── hooks/          # Theme and backend health hooks
│   │   ├── layouts/        # Responsive SaaS sidebar & header layout
│   │   ├── pages/          # Dashboard, New Comparison, History, Reports, Settings
│   │   ├── services/       # Typed API client and health service
│   │   ├── styles/         # Tailwind base styles & print stylesheet
│   │   ├── types/          # Shared TypeScript API/domain contracts
│   │   ├── utils/          # Formatting and class utilities
│   │   ├── App.tsx
│   │   └── main.tsx
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers and /api/health endpoint
│   │   ├── comparison/     # Phase 2 comparison engine protocol & contracts
│   │   ├── core/           # Config, logging, exceptions, upload security
│   │   ├── database/       # SQLite engine, session factory, health checks
│   │   ├── exporters/      # Excel & PDF exporter boundaries
│   │   ├── models/         # SQLAlchemy ORM metadata models
│   │   ├── schemas/        # Pydantic request/response & error envelopes
│   │   ├── services/       # Immutable file-processing boundary service
│   │   └── main.py         # FastAPI app factory & lifespan
│   ├── tests/              # Pytest suite (health, init, config, security)
│   └── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_SPECIFICATION.md
│   ├── COMPARISON_LOGIC.md
│   └── DEVELOPMENT_ROADMAP.md
├── .gitignore
└── README.md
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

Frontend UI: `http://127.0.0.1:5173` (or `http://localhost:5173`)

---

## Running Tests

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

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [API Specification](docs/API_SPECIFICATION.md)
- [Comparison Logic Specification](docs/COMPARISON_LOGIC.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
