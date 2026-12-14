# EXCELCOMPARE — Single-Project Vercel Deployment Guide

ExcelCompare deploys as a **single Vercel project** with zero external database or object-storage integrations:
- **Frontend:** React + TypeScript + Vite SPA built from `frontend/` into `frontend/dist`
- **Backend:** Python + FastAPI ASGI API via `api/index.py` executing genuinely stateless inspection, comparison, and report export calls (`/api/stateless/*`)

All frontend API requests target same-origin `/api/*` paths over HTTPS, routed via `vercel.json`. Uploaded workbooks and comparison state live only temporarily in browser memory during the active session and are never permanently persisted or shared across server `/tmp` instances.

---

## 1. Architecture on Vercel

```text
c:\EXCELCOMPARE project\
├── vercel.json             # Vite build + FastAPI /api/* + SPA fallback routing
├── api/
│   └── index.py            # FastAPI ASGI entrypoint (exposes `app`)
├── requirements.txt        # Lean production Python dependencies (no pandas/db/blob deps)
├── backend/
│   └── app/                # FastAPI routers (/api/health, /api/stateless/*, /api/workspaces/*)
└── frontend/               # React + Vite SPA holding active results & delete/undo state in memory
```

---

## 2. Upload Size Limits (Honest Vercel vs Local Behavior)

Vercel Serverless Functions enforce a hard **4.5 MB** HTTP request/response ceiling:
- **On Vercel (`VERCEL=1`):** The backend automatically enforces and reports `max_upload_size_mb = 4` (4 MB per file) and `max_combined_upload_size_mb = 4` (4 MB combined for File A + File B in `/api/stateless/compare`). Both limits stay safely inside Vercel's 4.5 MB serverless limit.
- **Local Development:** Without `VERCEL=1`, local runs default to `25` MB per file (`50` MB combined).

---

## 3. Environment Variables (Optional Overrides in Vercel)

No database or Blob storage tokens are required. In **Vercel Project Settings → Environment Variables**, only optional overrides apply:

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `ENVIRONMENT` | No | `production` (recommended) | Runtime label (`production`) |
| `DEBUG` | No | `false` | Disable debug tracebacks in production |
| `LOG_LEVEL` | No | `INFO` | Server log verbosity |
| `VITE_API_BASE_URL` | No | `/api` | Same-origin API prefix |

---

## 4. Exact Vercel Dashboard Setup Steps

1. Push the repository to GitHub (`main` branch).
2. Open [https://vercel.com/new](https://vercel.com/new) and import `su57DarshanDK/excelcompare`.
3. Under **Configure Project**:
   - Leave **Root Directory** at `./` (repository root, where `vercel.json` lives).
   - Framework Preset: **Other** (controlled by `vercel.json`).
   - Build Command: `cd frontend && npm ci && npm run build` (via `vercel.json`).
   - Output Directory: `frontend/dist` (via `vercel.json`).
4. Trigger **Deploy** — no Marketplace PostgreSQL or Vercel Blob store setup is required.
5. Verify `GET https://<your-app>.vercel.app/api/health` returns:
   - `"status": "ok"`
   - `"storage": { "mode": "stateless_memory", "temporary_only": true, ... }`
   - `"upload_policy": { "max_upload_size_mb": 4, "max_combined_upload_size_mb": 4, ... }`
