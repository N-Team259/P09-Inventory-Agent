# API & Agent Layer (`api/`)

This folder contains the FastAPI backend and the LLM agent orchestration for P09 (Inventory & Supplies Tracking Agent).

## Scope (Muhammad Jaber role)
- FastAPI app + REST endpoints for the web screens (auth, dashboard, items, operations, chat, approvals, reports).
- Bounded agent loop (max 5 rounds) with per-tool timeout (NFR-03).
- Online LLM API integration (key loaded from `.env`, never committed).
- Completeness checks (no guessing / no fabricated results).
- RBAC enforcement at API level (NFR-02) and approval separation (approve/reject are privileged actions).
- Agent execution logging to `agent_execution_log`.

## Canonical data tables (8)
The backend is aligned to Maryam's schema / `data/inventory_system.json` buckets:

1. `departments`
2. `items`
3. `batches`
4. `stock_movements`
5. `storage_locations`
6. `users`
7. `action_drafts`
8. `agent_execution_log`

## Quick start (local)
From the repo root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r api/requirements.txt

# Configure env (do NOT commit .env)
copy .env.example .env
# set DB_PATH to the SQLite file that contains the 8 tables

uvicorn api.app.main:app --reload
```

Open:
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

## Notes
- The DB access layer is centralized in `api/app/db.py` (single place to adapt to schema changes).
- `POST /chat` runs the bounded agent loop. If LLM is not configured, it returns an honest "not configured" response (no fabricated answer).
- The 5 smart tools are registered in `api/app/agent/tool_registry.py` and currently return `not_implemented` until Aya's implementations in `tools/smart_tools.py` are wired in.
- Auth is a scaffold (header/lookup based). Replace with real JWT/session auth before production.
