from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import db
from ..auth import Actor, get_actor

router = APIRouter(prefix="/operations", tags=["operations"])


@router.get("")
def list_operations(
    movement_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    actor: Actor = Depends(get_actor),
) -> dict:
    _ = actor
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "stock_movements"):
                raise HTTPException(status_code=503, detail="stock_movements table is not available.")
            if movement_type:
                rows = conn.execute(
                    """
                    SELECT * FROM stock_movements
                    WHERE upper(movement_type) = upper(?)
                    ORDER BY movement_id DESC LIMIT ? OFFSET ?
                    """,
                    (movement_type, limit, offset),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM stock_movements ORDER BY movement_id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            return {"operations": db.rows_to_dicts(rows), "limit": limit, "offset": offset}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="Operations could not be loaded.")


@router.get("/export")
def export_operations(actor: Actor = Depends(get_actor)) -> dict:
    """Scaffold export endpoint. Returns JSON payload; CSV/PDF export can be layered on."""
    _ = actor
    try:
        data = db.fetch_all("stock_movements", limit=1000)
        return {"format": "json", "count": len(data), "operations": data}
    except Exception:
        raise HTTPException(status_code=503, detail="Operations export could not be generated.")
