from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..auth import Actor, get_actor

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{report_id}")
def get_report(report_id: str, actor: Actor = Depends(get_actor)) -> dict:
    """Scaffold report endpoint.

    Real report generation (PDF/Excel) will be added after core endpoints stabilize.
    This endpoint returns a structured payload that can be rendered/exported later.
    """
    _ = actor
    key = report_id.strip().lower()
    try:
        with db.get_conn() as conn:
            if key in {"inventory", "inventory-summary"}:
                return {
                    "report_id": report_id,
                    "type": "inventory_summary",
                    "items": db.rows_to_dicts(conn.execute("SELECT * FROM items ORDER BY item_id LIMIT 500").fetchall()) if db.table_exists(conn, "items") else [],
                }
            if key in {"movements", "stock-movements"}:
                return {
                    "report_id": report_id,
                    "type": "stock_movements",
                    "movements": db.rows_to_dicts(conn.execute("SELECT * FROM stock_movements ORDER BY movement_id DESC LIMIT 500").fetchall()) if db.table_exists(conn, "stock_movements") else [],
                }
            if key in {"drafts", "action-drafts"}:
                return {
                    "report_id": report_id,
                    "type": "action_drafts",
                    "drafts": db.rows_to_dicts(conn.execute("SELECT * FROM action_drafts ORDER BY draft_id DESC LIMIT 500").fetchall()) if db.table_exists(conn, "action_drafts") else [],
                }
    except Exception:
        raise HTTPException(status_code=503, detail="Report could not be generated.")

    raise HTTPException(status_code=404, detail=f"Unknown report '{report_id}'. Use inventory, movements, or drafts.")
