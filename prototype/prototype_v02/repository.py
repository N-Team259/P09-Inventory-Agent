from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from db.seed import DB_PATH, connect as _seed_connect, init_db as _init_db


def _path(db_path: Path | str | None = None) -> Path:
    return Path(db_path) if db_path is not None else Path(DB_PATH)


def connect(db_path: Path | str | None = None):
    return _seed_connect(_path(db_path))


def init_db(db_path: Path | str | None = None, force: bool = False) -> Path:
    return _init_db(_path(db_path), force)


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _connection(conn: Any, db_path: Path | str | None) -> tuple[Any, bool]:
    if conn is not None:
        return conn, False
    return connect(_path(db_path)), True


def _finish(conn: Any, owns: bool) -> None:
    if owns:
        conn.close()


def get_balances(conn: Any = None, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    c, owns = _connection(conn, db_path)
    try:
        rows = c.execute(
            """SELECT i.item_code, i.name, i.department_code, d.name AS department_name,
                      i.unit, i.reorder_point, COALESCE(SUM(b.remaining_quantity), 0) AS quantity
               FROM items i
               JOIN departments d ON d.code = i.department_code
               LEFT JOIN batches b ON b.item_code = i.item_code
               GROUP BY i.item_code
               ORDER BY i.department_code, i.item_code"""
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        _finish(c, owns)


def get_consumption(item_code: str, conn: Any = None, db_path: Path | str | None = None) -> list[float]:
    c, owns = _connection(conn, db_path)
    try:
        rows = c.execute(
            """SELECT quantity FROM stock_movements
               WHERE item_code = ? AND movement_type = 'OUT' ORDER BY created_at""",
            (item_code,),
        ).fetchall()
        return [float(row["quantity"]) for row in rows]
    finally:
        _finish(c, owns)

def get_batches(item_code: str | None = None, conn: Any = None, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    """قراءة فقط: جلب الدفعات (لا تعدّل أي رصيد)."""
    c, owns = _connection(conn, db_path)
    try:
        if item_code:
            rows = c.execute(
                """SELECT b.batch_code, b.item_code, i.name AS item_name, b.remaining_quantity, b.expiry_date,
                          b.received_date, b.location_code
                   FROM batches b JOIN items i ON i.item_code = b.item_code
                   WHERE b.item_code = ? ORDER BY (b.expiry_date IS NULL), b.expiry_date, b.batch_code""",
                (item_code,),
            ).fetchall()
        else:
            rows = c.execute(
                """SELECT b.batch_code, b.item_code, i.name AS item_name, b.remaining_quantity, b.expiry_date,
                          b.received_date, b.location_code
                   FROM batches b JOIN items i ON i.item_code = b.item_code
                   ORDER BY b.item_code, (b.expiry_date IS NULL), b.expiry_date, b.batch_code"""
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        _finish(c, owns)


def get_state(db_path: Path | str | None = None) -> dict[str, Any]:
    c = connect(_path(db_path))
    try:
        drafts = [dict(r) for r in c.execute("SELECT * FROM action_drafts ORDER BY id DESC").fetchall()]
        logs = [dict(r) for r in c.execute(
            "SELECT * FROM agent_execution_log ORDER BY id DESC LIMIT 100").fetchall()]
        users = [dict(r) for r in c.execute("SELECT id, username, full_name, role FROM users ORDER BY id").fetchall()]
        departments = [dict(r) for r in c.execute("SELECT * FROM departments ORDER BY code").fetchall()]
        balances = get_balances(c)
        low_stock = sum(1 for b in balances if b["quantity"] < b["reorder_point"])
        return {
            "users": users,
            "departments": departments,
            "items": balances,
            "drafts": drafts,
            "logs": logs,
            "kpis": {
                "items": len(balances),
                "departments": len(departments),
                "low_stock": low_stock,
                "pending_approvals": sum(1 for d in drafts if d["status"] == "PENDING"),
            },
        }
    finally:
        c.close()


def create_draft(tool_name: str, payload: dict[str, Any], created_by_user_id: int,
                 db_path: Path | str | None = None) -> int:
    c = connect(_path(db_path))
    try:
        cur = c.execute(
            """INSERT INTO action_drafts
               (draft_type, tool_name, payload_json, status, created_by_user_id, created_at)
               VALUES ('TRANSFER_ORDER', ?, ?, 'PENDING', ?, ?)""",
            (tool_name, json.dumps(payload, ensure_ascii=False), created_by_user_id, now_iso()),
        )
        c.commit()
        return int(cur.lastrowid)
    finally:
        c.close()


def approve_draft(draft_id: int, reviewer_user_id: int, decision: str, notes: str = "",
                  db_path: Path | str | None = None) -> dict[str, Any]:
    if decision not in ("APPROVED", "REJECTED"):
        raise ValueError("القرار يجب أن يكون APPROVED أو REJECTED.")
    c = connect(_path(db_path))
    try:
        draft = c.execute("SELECT * FROM action_drafts WHERE id = ?", (draft_id,)).fetchone()
        if draft is None:
            raise ValueError("المسودة غير موجودة.")
        if draft["status"] != "PENDING":
            raise ValueError("تمت مراجعة هذه المسودة مسبقاً.")
        reviewer = c.execute("SELECT id, role FROM users WHERE id = ?", (reviewer_user_id,)).fetchone()
        if reviewer is None or reviewer["role"] != "APPROVER":
            raise PermissionError("فقط المستخدم المعتمد (APPROVER) يملك صلاحية الاعتماد أو الرفض.")

        reviewed_at = now_iso()
        c.execute(
            """UPDATE action_drafts
               SET status = ?, reviewed_by_user_id = ?, reviewed_at = ?, review_notes = ?
               WHERE id = ?""",
            (decision, reviewer_user_id, reviewed_at, notes.strip(), draft_id),
        )

        if decision == "APPROVED":
            payload = json.loads(draft["payload_json"])
            required = ("from_item_code", "to_item_code", "quantity", "from_department", "to_department")
            for key in required:
                if key not in payload:
                    raise ValueError(f"بيانات المسودة ناقصة: الحقل {key} مفقود.")
            qty = payload["quantity"]
            if not isinstance(qty, (int, float)) or isinstance(qty, bool) or qty <= 0:
                raise ValueError("كمية النقل في المسودة غير صحيحة.")

            donor = c.execute(
                """SELECT batch_code, remaining_quantity FROM batches
                   WHERE item_code = ? ORDER BY (expiry_date IS NULL), expiry_date LIMIT 1""",
                (payload["from_item_code"],),
            ).fetchone()
            receiver = c.execute(
                """SELECT batch_code, remaining_quantity FROM batches
                   WHERE item_code = ? ORDER BY (expiry_date IS NULL), expiry_date LIMIT 1""",
                (payload["to_item_code"],),
            ).fetchone()
            if donor is None or receiver is None:
                raise ValueError("إحدى الدفعات المرتبطة بالمادة غير موجودة.")
            if donor["remaining_quantity"] < qty:
                raise ValueError("الرصيد المتاح في الدفعة المرسلة لا يكفي لتنفيذ النقل.")

            c.execute(
                """INSERT INTO stock_movements
                   (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
                   VALUES ('TRANSFER_OUT', ?, ?, ?, ?, ?, ?, ?)""",
                (payload["from_item_code"], donor["batch_code"], qty, payload["from_department"],
                 payload["to_department"], draft_id, reviewed_at),
            )
            c.execute(
                """INSERT INTO stock_movements
                   (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
                   VALUES ('TRANSFER_IN', ?, ?, ?, ?, ?, ?, ?)""",
                (payload["to_item_code"], receiver["batch_code"], qty, payload["from_department"],
                 payload["to_department"], draft_id, reviewed_at),
            )
            c.execute("UPDATE batches SET remaining_quantity = remaining_quantity - ? WHERE batch_code = ?",
                      (qty, donor["batch_code"]))
            c.execute("UPDATE batches SET remaining_quantity = remaining_quantity + ? WHERE batch_code = ?",
                      (qty, receiver["batch_code"]))

        c.commit()
        return {"status": decision, "draft_id": draft_id, "reviewed_by_user_id": reviewer_user_id,
                "reviewed_at": reviewed_at}
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def log_execution(request_id: str, session_id: str, step_number: int, tool_name: str,
                  input_data: Any, output_data: Any, status: str, duration_ms: float,
                  db_path: Path | str | None = None) -> None:
    c = connect(_path(db_path))
    try:
        c.execute(
            """INSERT INTO agent_execution_log
               (request_id, session_id, step_number, tool_name, input_json, output_json, status, duration_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (request_id, session_id, step_number, tool_name,
             json.dumps(input_data, ensure_ascii=False), json.dumps(output_data, ensure_ascii=False),
             status, round(float(duration_ms), 2), now_iso()),
        )
        c.commit()
    finally:
        c.close()


def get_user(user_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    c = connect(_path(db_path))
    try:
        row = c.execute("SELECT id, username, full_name, role, department_scope FROM users WHERE id = ?",
                        (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        c.close()

def get_report_data(db_path: Path | str | None = None) -> dict[str, Any]:
    """قراءة فقط: تجميع بيانات التقرير مع ربط كل رقم بمعرّف سجل/حساب."""
    c = connect(_path(db_path))
    try:
        users = [dict(r) for r in c.execute(
            "SELECT id, username, full_name, role, department_scope FROM users ORDER BY id").fetchall()]
        users_by_id = {u["id"]: u for u in users}

        logs = [dict(r) for r in c.execute(
            "SELECT * FROM agent_execution_log ORDER BY id ASC").fetchall()]
        drafts = [dict(r) for r in c.execute(
            "SELECT * FROM action_drafts ORDER BY id ASC").fetchall()]

        # أسئلة المستخدم: من سجلات user_message
        questions = []
        for log in logs:
            if log.get("tool_name") == "user_message":
                inp = {}
                try:
                    inp = json.loads(log.get("input_json") or "{}")
                except Exception:
                    inp = {"raw": log.get("input_json")}
                uid = inp.get("user_id")
                u = users_by_id.get(uid, {})
                questions.append({
                    "log_id": log["id"],
                    "request_id": log.get("request_id"),
                    "created_at": log.get("created_at"),
                    "user_id": uid,
                    "user_name": u.get("full_name"),
                    "user_role": u.get("role") or inp.get("user_role"),
                    "message": inp.get("message"),
                })

        # استدعاءات الأدوات (كل ما ليس user_message/llm meta الخاصة بالرسالة النهائية يُعرض، مع إبراز الأدوات)
        tool_calls = []
        for log in logs:
            name = log.get("tool_name") or ""
            # نعرض سجلات الأدوات والـ llm_answer والأحداث المهمة
            if name == "user_message":
                continue
            inp = _safe_json(log.get("input_json"))
            out = _safe_json(log.get("output_json"))
            tool_calls.append({
                "log_id": log["id"],
                "request_id": log.get("request_id"),
                "step_number": log.get("step_number"),
                "tool_name": name,
                "status": log.get("status"),
                "duration_ms": log.get("duration_ms"),
                "created_at": log.get("created_at"),
                "input": inp,
                "output": out,
            })

        # المسودات + قرار الاعتماد
        draft_rows = []
        for d in drafts:
            payload = _safe_json(d.get("payload_json"))
            reviewer = users_by_id.get(d.get("reviewed_by_user_id"))
            creator = users_by_id.get(d.get("created_by_user_id"))
            draft_rows.append({
                "draft_id": d["id"],
                "draft_type": d.get("draft_type"),
                "tool_name": d.get("tool_name"),
                "status": d.get("status"),
                "created_by_user_id": d.get("created_by_user_id"),
                "created_by_name": (creator or {}).get("full_name"),
                "created_at": d.get("created_at"),
                "reviewed_by_user_id": d.get("reviewed_by_user_id"),
                "reviewed_by_name": (reviewer or {}).get("full_name"),
                "reviewed_at": d.get("reviewed_at"),
                "review_notes": d.get("review_notes"),
                "payload": payload,
            })

        return {
            "generated_at": now_iso(),
            "users": users,
            "questions": questions,
            "tool_calls": tool_calls,
            "drafts": draft_rows,
            "notes": [
                "كل رقم في هذا التقرير مرتبط بمعرّف سجل (log_id) أو مسودة (draft_id) أو حساب مستخدم (user_id).",
                "النتائج التقديرية (مثل التنبؤ) مبنية على بيانات الإدخال المسجلة وليست قياساً واقعياً مستقبلياً.",
                "البيانات الناقصة/غير المتوفرة تظهر بوضوح كـ null أو 'غير متوفر'.",
            ],
        }
    finally:
        c.close()


def _safe_json(text: Any) -> Any:
    if text is None:
        return None
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text)
    except Exception:
        return {"raw_text": str(text)}

