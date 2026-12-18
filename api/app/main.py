from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers import approvals, auth, chat, dashboard, health, items, operations, reports

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "P09 Inventory Agent backend (scaffold). "
        "Agent proposes actions; humans approve. "
        "Canonical tables: departments, items, batches, stock_movements, storage_locations, users, action_drafts, agent_execution_log."
    ),
)

# CORS for local frontend/dev. Tighten in production.
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(items.router)
app.include_router(dashboard.router)
app.include_router(operations.router)
app.include_router(chat.router)
app.include_router(approvals.router)
app.include_router(reports.router)


@app.get("/")
def root() -> dict:
    return {
        "name": settings.app_name,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }
