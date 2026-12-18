from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from .. import db
from ..auth import Actor, can_approve, get_actor, require_roles
from ..schemas import ApprovalDecision

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _set_status(draft_id: int, decision: str, reviewer_user_id: int, reason: str | None) -> dict:
    with db.get_conn() as conn:
        if not db.table_exists(conn, "action_drafts"):
            raise HTTPException(status_code=503, detail="action_drafts table is not available.")
        row = conn.execute("SELECT * FROM action_drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Draft {draft_id} was not found.")
        current = dict(row)
        if str(current.get("status", "")).upper() != "PENDING":
            raise HTTPException(
                status_code=409,
                detail=f"Draft {draft_id} is already '{current.get('status')}' and cannot be changed.",
            )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(action_drafts)").fetchall()}
        updates: dict[str, object] = {"status": decision}
        if "reviewed_by_user_id" in cols:
            updates["reviewed_by_user_id"] = reviewer_user_id
        if "reviewed_at" in cols:
            updates["reviewed_at"] = _utc_now()
        if "reason" in cols and reason is not None:
            updates["reason"] = reason
        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        params = tuple(updates.values()) + (draft_id,)
        conn.execute(f"UPDATE action_drafts SET {set_clause} WHERE draft_id = ?", params)
        updated = conn.execute("SELECT * FROM action_drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        return db.row_to_dict(updated) or {"draft_id": draft_id, **updates}


@router.get("")
def list_drafts(actor: Actor = Depends(get_actor)) -> dict:
    _ = actor
    try:
        return {"drafts": db.fetch_all("action_drafts", limit=200, order_by="draft_id")}
    except Exception:
        raise HTTPException(status_code=503, detail="Action drafts could not be loaded.")


@router.post("/{draft_id}/approve")
def approve_draft(draft_id: int, payload: ApprovalDecision, actor: Actor = Depends(get_actor)) -> dict:
    if not can_approve(actor):
        require_roles(actor, ["SUPERVISOR", "ADMIN"])
    try:
        return _set_status(draft_id, "APPROVED", payload.reviewer_user_id, payload.reason)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Draft could not be approved.")


@router.post("/{draft_id}/reject")
def reject_draft(draft_id: int, payload: ApprovalDecision, actor: Actor = Depends(get_actor)) -> dict:
    if not can_approve(actor):
        require_roles(actor, ["SUPERVISOR", "ADMIN"])
    if not payload.reason or not payload.reason.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"detail": "Rejection reason is required.", "field": "reason", "hint": "Provide a short reason."},
        )
    try:
        return _set_status(draft_id, "REJECTED", payload.reviewer_user_id, payload.reason.strip())
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Draft could not be rejected.")
