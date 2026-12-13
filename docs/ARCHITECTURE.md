# EXCELCOMPARE — System Architecture

## 1. Architectural Principles

EXCELCOMPARE is designed around strict separation of concerns, source file immutability, deterministic comparison semantics, and clean domain boundaries:

1. **Decoupled Frontend & Backend:** The React SPA communicates exclusively over versioned JSON endpoints (`/api/*`) with typed Pydantic contracts and structured error envelopes.
2. **Source File Immutability:** Original uploaded `.xlsx` and `.xls` workbooks are never edited in place. Intake bytes are validated, fingerprinted with SHA-256, and staged into isolated ephemeral directories only for the duration of read-only parsing.
3. **Zero Public Exposure of Documents:** Uploaded files are never served over static routes or stored in web-accessible directories. SQLite stores only job metadata, configuration snapshots, SHA-256 digests, and aggregate audit counts.
4. **Traceable Observability:** Every HTTP request receives a correlation ID (`X-Request-ID`), propagated through structured logs and error responses.

---

## 2. High-Level Component Diagram

```text
+-------------------------------------------------------------------+
|                     React + TypeScript SPA                        |
|  Layouts | Pages | Hooks | Services (apiClient) | Print CSS       |
+---------------------------------+---------------------------------+
                                  | HTTP/JSON (/api/*)
                                  v
+-------------------------------------------------------------------+
|                     FastAPI Application Layer                     |
|  CORS | Request-ID Middleware | Exception Handlers | Routers      |
+-----------------+-------------------------------+-----------------+
                  |                               |
                  v                               v
+---------------------------------+ +-------------------------------+
|  FileProcessingBoundaryService  | |  Comparison & Export Layers   |
|  - Filename sanitization        | |  - app/comparison/ (Phase 2)  |
|  - .xlsx/.xls extension check   | |  - app/exporters/  (Phase 3+) |
|  - Magic-byte signature verify  | +-------------------------------+
|  - Size bounds & SHA-256 hash   |
|  - Ephemeral temp workspace     |
+-----------------+---------------+
                  |
                  v
+-------------------------------------------------------------------+
|                    SQLite Persistence Layer                       |
|  SQLAlchemy Engine | comparison_jobs table | Health Probe         |
+-------------------------------------------------------------------+
```

---

## 3. Backend Layer Responsibilities

| Package | Responsibility |
| :--- | :--- |
| `app/core/config.py` | Typed environment settings via `pydantic-settings` (CORS, DB URL, upload caps, TTL). |
| `app/core/logging.py` | Standardized console logging with `request_id` context variable injection. |
| `app/core/exceptions.py` | Domain exceptions (`FileSecurityError`, `ValidationAppError`) and uniform JSON error handler. |
| `app/core/security.py` | Path-traversal sanitization, `.xlsx`/`.xls` magic-byte checks, isolated workspace context manager, TTL sweeper. |
| `app/database/session.py` | SQLite directory provisioning, engine creation, `PRAGMA foreign_keys=ON`, and health checks. |
| `app/models/` | SQLAlchemy ORM definitions (`ComparisonJob`). |
| `app/schemas/` | Pydantic data contracts (`HealthResponse`, `ErrorResponse`, `ComparisonConfigSchema`). |
| `app/services/` | `FileProcessingBoundaryService` enforcing intake validation and workspace isolation. |
| `app/comparison/` | Protocol definitions for Phase 2 single/composite identification and field diffing. |
| `app/exporters/` | Protocol definitions for OpenPyXL Excel and ReportLab PDF report generation. |

---

## 4. Security & Data Privacy Architecture

- **Extension Allowlist:** Only `.xlsx` and `.xls` are accepted.
- **Magic-Byte Inspection:** Rejects renamed non-Excel payloads (e.g., HTML, CSV, executables) by checking ZIP signatures (`PK\x03\x04`) for `.xlsx` and OLE2 signatures (`D0 CF 11 E0 A1 B1 1A E1`) for `.xls`.
- **Upload Size Limits:** Enforced before staging (`MAX_UPLOAD_SIZE_MB`, default `25 MB`).
- **Automatic Cleanup:** `secure_temp_workspace()` deletes temporary job folders in a `finally` block; `cleanup_expired_temp_files()` sweeps any orphaned folders on startup and shutdown.
