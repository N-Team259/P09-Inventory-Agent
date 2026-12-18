"""
SQLite data-access layer.

This module is the ONLY place that should know SQL/table details (see role plan risk
mitigation: "Keep all queries in db.py; sync schema changes in the team meeting").

Canonical tables (8) per Maryam's schema / project README:
  - departments
  - items
  - batches
  - stock_movements
  - storage_locations
  - users
  - action_drafts
  - agent_execution_log
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from .config import settings

CANONICAL_TABLES: tuple[str, ...] = (
    "departments",
    "items",
    "batches",
    "stock_movements",
    "storage_locations",
    "users",
    "action_drafts",
    "agent_execution_log",
)


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or settings.db_path)
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [{k: r[k] for k in r.keys()} for r in rows]


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    q = "SELECT 1 FROM sqlite_master WHERE type='table' AND lower(name)=lower(?) LIMIT 1"
    return conn.execute(q, (table,)).fetchone() is not None


def list_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def missing_canonical_tables(conn: sqlite3.Connection) -> list[str]:
    existing = {t.lower() for t in list_tables(conn)}
    return [t for t in CANONICAL_TABLES if t.lower() not in existing]


def fetch_all(
    table: str,
    *,
    limit: int = 100,
    offset: int = 0,
    order_by: str | None = None,
) -> list[dict[str, Any]]:
    """Generic read helper for simple list endpoints. `table` must be canonical."""
    if table not in CANONICAL_TABLES:
        raise ValueError(f"Unsupported table: {table}")
    safe_order = f" ORDER BY {order_by}" if order_by and order_by.isidentifier() else ""
    sql = f"SELECT * FROM {table}{safe_order} LIMIT ? OFFSET ?"  # nosec B608 - table is allowlisted
    with get_conn() as conn:
        rows = conn.execute(sql, (limit, offset)).fetchall()
        return rows_to_dicts(rows)


def fetch_one(table: str, key_column: str, value: Any) -> dict[str, Any] | None:
    if table not in CANONICAL_TABLES:
        raise ValueError(f"Unsupported table: {table}")
    if not key_column.isidentifier():
        raise ValueError("Invalid key column")
    sql = f"SELECT * FROM {table} WHERE {key_column} = ? LIMIT 1"  # nosec B608 - allowlisted
    with get_conn() as conn:
        row = conn.execute(sql, (value,)).fetchone()
        return row_to_dict(row)


def execute_write(sql: str, params: tuple[Any, ...] = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE and return lastrowid/rowcount as appropriate."""
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        return int(cur.lastrowid or cur.rowcount)


def fetch_rows(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        return rows_to_dicts(rows)


def fetch_row(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(sql, params).fetchone()
        return row_to_dict(row)
