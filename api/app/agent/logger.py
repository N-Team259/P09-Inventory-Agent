"""Write agent execution records to agent_execution_log.

Schema is owned by Maryam; this module writes defensively and only uses columns that
are expected to exist. If the DB/table is missing, logging becomes a no-op so the API
can still run in scaffold mode.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .. import db


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def log_tool_execution(
    *,
    user_id: int | None,
    tool_name: str,
    input_payload: dict[str, Any] | None,
    output_payload: dict[str, Any] | None,
    status: str,
    error_message: str | None = None,
    draft_id: int | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
    duration_ms: int | None = None,
) -> None:
    started_at = started_at or _utc_now()
    finished_at = finished_at or _utc_now()
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "agent_execution_log"):
                return
            cols = {r[1] for r in conn.execute("PRAGMA table_info(agent_execution_log)").fetchall()}
            data: dict[str, Any] = {
                "draft_id": draft_id,
                "user_id": user_id,
                "tool_name": tool_name,
                "input_json": json.dumps(input_payload or {}, ensure_ascii=False),
                "output_json": json.dumps(output_payload or {}, ensure_ascii=False),
                "status": status,
                "error_message": error_message,
                "started_at": started_at,
                "finished_at": finished_at,
                "duration_ms": duration_ms,
            }
            filtered = {k: v for k, v in data.items() if k in cols}
            if not filtered:
                return
            keys = list(filtered.keys())
            placeholders = ", ".join(["?"] * len(keys))
            sql = f"INSERT INTO agent_execution_log ({', '.join(keys)}) VALUES ({placeholders})"
            conn.execute(sql, tuple(filtered[k] for k in keys))
    except Exception:
        # Logging must never break the main request path.
        return
