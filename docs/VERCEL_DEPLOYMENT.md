# EXCELCOMPARE — Single-Project Vercel Deployment Guide

ExcelCompare deploys as a **single Vercel project** serving both:
- **Frontend:** React + TypeScript + Vite SPA built from `frontend/` into `frontend/dist`
- **Backend:** Python + FastAPI ASGI API via `api/index.py` (with `api/blob_upload.mjs` assisting private direct-to-Blob uploads for >4 MB workbooks)

All frontend API requests target same-origin `/api/*` paths over HTTPS, routed via `vercel.json`.

---

## 1. Architecture on Vercel

```text
c:\EXCELCOMPARE project\
├── vercel.json             # Vite build + FastAPI /api/* + SPA fallback routing
├── api/
│   ├── index.py            # FastAPI ASGI entrypoint (exposes `app`)
│   └── blob_upload.mjs     # Private Vercel Blob client-token endpoint for >4 MB uploads
├── requirements.txt        # Lean production Python dependencies (no pandas/numpy bloat)
├── package.json            # Root Node runtime dependency (@vercel/blob) for api/blob_upload.mjs
├── backend/
│   └── app/
│       ├── storage/        # VercelPrivateBlobStorage (production) / LocalFileBlobStorage (dev)
│       ├── models/         # WorkspaceSession, ComparisonArtifact, ComparisonJob (PostgreSQL / SQLite)
│       └── ...
└── frontend/               # React + Vite application
```

---

## 2. Required Vercel Marketplace Storage Integrations

Because Vercel serverless functions have an ephemeral `/tmp` filesystem per invocation:

1. **PostgreSQL Database (via Vercel Marketplace)**
   - Recommended options in Vercel Marketplace **Storage**: **Neon Serverless Postgres** or **Supabase Postgres** (or any managed PostgreSQL integration).
   - Stores:
     - `workspace_sessions` (opaque workspace metadata & TTL expiration)
     - `comparison_artifacts` (full comparison snapshots, Row Delete Undo buffer, Column Delete Undo buffer)
     - `comparison_jobs` (Comparison History table)
   - Env vars automatically read by backend: `DATABASE_URL` or `POSTGRES_URL` / `POSTGRES_PRISMA_URL` / `POSTGRES_URL_NON_POOLING` (normalized automatically to `postgresql+psycopg://`).

2. **Vercel Blob (Private Store)**
   - Create a **Vercel Blob** store with **Private** access (never Public) in your Vercel Project Storage tab.
   - Stores:
     - Uploaded File A & File B Excel workbooks under private keys (`workspaces/{workspace_id}/{workbook_id}...`)
     - Generated `.xlsx` and `.pdf` comparison reports under private keys (`exports/{workspace_id}/...`)
   - Env var automatically linked: `BLOB_READ_WRITE_TOKEN`.

---

## 3. Environment Variables to Configure in Vercel

In **Vercel Project Settings &rarr; Environment Variables** (Production & Preview):

| Variable | Source | Required | Purpose |
|---|---|---|---|
| `ENVIRONMENT` | Manual | Yes | Set to `production` |
| `DEBUG` | Manual | Yes | Set to `false` |
| `LOG_LEVEL` | Manual | No | Default `INFO` |
| `POSTGRES_URL` or `DATABASE_URL` | Marketplace Postgres | Yes | PostgreSQL connection string |
| `BLOB_READ_WRITE_TOKEN` | Vercel Blob (Private) | Yes | Private Excel & export object storage |
| `VITE_API_BASE_URL` | Manual | Recommended | Set to `/api` (same-domain proxy) |
| `MAX_UPLOAD_SIZE_MB` | Manual | No | Default `25` |
| `TEMP_FILE_TTL_SECONDS` | Manual | No | Default `900` (15 min) |

> Original uploaded `.xlsx` / `.xls` workbooks are never modified or exposed via public URLs. Direct >4 MB browser uploads use private client upload tokens (`access: "private"`) and are immediately re-validated server-side for extension, magic bytes, size, and structure before staging.

---

## 4. Exact Vercel Dashboard Setup Steps

1. Push the repository to GitHub (`main` branch).
2. Open [https://vercel.com/new](https://vercel.com/new) and import `su57DarshanDK/excelcompare`.
3. Under **Configure Project**:
   - Leave **Root Directory** at `./` (repository root, where `vercel.json` lives).
   - Framework Preset: **Other** (controlled by `vercel.json`).
   - Build Command: handled automatically by `vercel.json` (`cd frontend && npm ci && npm run build`).
   - Output Directory: handled automatically by `vercel.json` (`frontend/dist`).
4. Before or right after initial project creation, open the project's **Storage** tab:
   - Click **Connect Store &rarr; Blob**, create/link a **Private** Vercel Blob store (`BLOB_READ_WRITE_TOKEN`).
   - Click **Browse Marketplace / Storage &rarr; Neon (or Postgres)**, create/link a PostgreSQL database (`DATABASE_URL` / `POSTGRES_URL`).
5. Open **Settings &rarr; Environment Variables**, set `ENVIRONMENT=production`, `DEBUG=false`, `VITE_API_BASE_URL=/api`.
6. Trigger **Deploy** (or Redeploy after linking Storage so the new env vars take effect).
7. Verify `GET https://<your-app>.vercel.app/api/health` returns:
   - `"status": "ok"`
   - `"database": { "status": "connected", "engine": "postgresql" }`
   - `"storage": { "mode": "vercel_blob", "direct_upload_enabled": true, ... }`
8. Open `https://<your-app>.vercel.app/` and test uploading File A & File B, running a comparison, deleting/undoing rows and columns, downloading `.xlsx` and `.pdf`, and viewing Comparison History.
