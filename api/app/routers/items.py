from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from .. import db
from ..auth import Actor, can_create_item, get_actor, require_roles
from ..schemas import Item

router = APIRouter(prefix="/items", tags=["items"])


@router.get("")
def list_items(
    q: str | None = Query(default=None, description="Search by item name (case-insensitive)"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    actor: Actor = Depends(get_actor),
) -> dict[str, Any]:
    _ = actor  # view allowed for all known roles
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "items"):
                raise HTTPException(status_code=503, detail="items table is not available.")
            if q:
                rows = conn.execute(
                    "SELECT * FROM items WHERE lower(name) LIKE lower(?) ORDER BY item_id LIMIT ? OFFSET ?",
                    (f"%{q.strip()}%", limit, offset),
                ).fetchall()
                total = conn.execute(
                    "SELECT COUNT(*) FROM items WHERE lower(name) LIKE lower(?)",
                    (f"%{q.strip()}%",),
                ).fetchone()[0]
            else:
                rows = conn.execute(
                    "SELECT * FROM items ORDER BY item_id LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
                total = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            return {"items": db.rows_to_dicts(rows), "total": int(total), "limit": limit, "offset": offset}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="Could not read items from the database.")


@router.get("/{item_id}")
def get_item(item_id: int, actor: Actor = Depends(get_actor)) -> dict[str, Any]:
    _ = actor
    try:
        item = db.fetch_one("items", "item_id", item_id)
    except Exception:
        raise HTTPException(status_code=503, detail="Could not read item from the database.")
    if item is None:
        raise HTTPException(status_code=404, detail=f"Item {item_id} was not found.")
    return item


@router.post("", status_code=status.HTTP_201_CREATED)
def create_item(payload: Item, actor: Actor = Depends(get_actor)) -> dict[str, Any]:
    if not can_create_item(actor):
        require_roles(actor, ["RECEIVING_CLERK", "ADMIN"])  # raises 403
    data = payload.model_dump(exclude_none=True)
    if not data.get("name"):
        raise HTTPException(
            status_code=400,
            detail={"detail": "Item name is required.", "field": "name", "hint": "Provide a non-empty name."},
        )
    cols = [k for k in data.keys() if k.isidentifier()]
    if not cols:
        raise HTTPException(status_code=400, detail="No valid fields provided for item creation.")
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT INTO items ({', '.join(cols)}) VALUES ({placeholders})"
    try:
        with db.get_conn() as conn:
            cur = conn.execute(sql, tuple(data[c] for c in cols))
            item_id = cur.lastrowid
            row = conn.execute("SELECT * FROM items WHERE rowid = ?", (cur.lastrowid,)).fetchone()
            if row is None and item_id:
                row = conn.execute("SELECT * FROM items WHERE item_id = ?", (item_id,)).fetchone()
            return db.row_to_dict(row) or {"item_id": item_id, **data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Item could not be created: {e.__class__.__name__}.")


@router.put("/{item_id}")
def update_item(item_id: int, payload: Item, actor: Actor = Depends(get_actor)) -> dict[str, Any]:
    if not can_create_item(actor):
        require_roles(actor, ["RECEIVING_CLERK", "ADMIN"])
    data = payload.model_dump(exclude_none=True)
    data.pop("item_id", None)
    if not data:
        raise HTTPException(status_code=400, detail="No fields provided to update.")
    cols = [k for k in data.keys() if k.isidentifier()]
    sets = ", ".join([f"{c} = ?" for c in cols])
    sql = f"UPDATE items SET {sets} WHERE item_id = ?"
    try:
        with db.get_conn() as conn:
            cur = conn.execute(sql, tuple(data[c] for c in cols) + (item_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail=f"Item {item_id} was not found.")
            row = conn.execute("SELECT * FROM items WHERE item_id = ?", (item_id,)).fetchone()
            return db.row_to_dict(row) or {"item_id": item_id}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Item could not be updated.")
