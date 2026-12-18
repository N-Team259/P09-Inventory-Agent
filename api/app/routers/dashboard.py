from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..auth import Actor, get_actor

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _count(conn, table: str) -> int:
    if not db.table_exists(conn, table):
        return 0
    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()  # nosec B608 - allowlisted name
    return int(row[0]) if row else 0


@router.get("/summary")
def summary(actor: Actor = Depends(get_actor)) -> dict:
    _ = actor
    try:
        with db.get_conn() as conn:
            return {
                "departments": _count(conn, "departments"),
                "items": _count(conn, "items"),
                "batches": _count(conn, "batches"),
                "storage_locations": _count(conn, "storage_locations"),
                "users": _count(conn, "users"),
                "pending_drafts": (
                    int(conn.execute("SELECT COUNT(*) FROM action_drafts WHERE upper(status)='PENDING'").fetchone()[0])
                    if db.table_exists(conn, "action_drafts")
                    else 0
                ),
            }
    except Exception:
        raise HTTPException(status_code=503, detail="Dashboard summary could not be loaded.")


@router.get("/movement")
def movement(actor: Actor = Depends(get_actor)) -> dict:
    """Basic movement aggregate for the last 7 days (scaffold)."""
    _ = actor
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "stock_movements"):
                return {"points": [], "note": "stock_movements table not available"}
            # Works when created_at is ISO-like text; otherwise returns raw grouped values.
            rows = conn.execute(
                """
                SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS movements
                FROM stock_movements
                WHERE created_at IS NOT NULL
                GROUP BY substr(created_at, 1, 10)
                ORDER BY day DESC
                LIMIT 7
                """
            ).fetchall()
            points = [dict(r) for r in rows][::-1]
            return {"points": points}
    except Exception:
        raise HTTPException(status_code=503, detail="Movement data could not be loaded.")


@router.get("/alerts")
def alerts(actor: Actor = Depends(get_actor)) -> dict:
    """Low-stock placeholder based on reorder_limit when quantity data is available."""
    _ = actor
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "items"):
                return {"alerts": [], "note": "items table not available"}
            # Heuristic: if batches exist, compute on-hand per item; else return empty scaffold.
            if db.table_exists(conn, "batches"):
                rows = conn.execute(
                    """
                    SELECT i.item_id, i.name, i.reorder_limit,
                           COALESCE(SUM(b.quantity), 0) AS on_hand
                    FROM items i
                    LEFT JOIN batches b ON b.item_id = i.item_id
                    GROUP BY i.item_id, i.name, i.reorder_limit
                    HAVING i.reorder_limit IS NOT NULL AND COALESCE(SUM(b.quantity), 0) <= i.reorder_limit
                    ORDER BY on_hand ASC
                    LIMIT 20
                    """
                ).fetchall()
                return {"alerts": [dict(r) for r in rows]}
            return {"alerts": [], "note": "No batch quantity data available for low-stock calculation."}
    except Exception:
        raise HTTPException(status_code=503, detail="Alerts could not be loaded.")
