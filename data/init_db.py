#!/usr/bin/env python3
"""Create data/inventory.db from data/inventory_system.json.

- Keeps table/column names character-for-character as in the JSON (users table named `users`).
- Adds safe_for_hazardous to storage_locations (1 for medical storage / LOC002).
- Appends 5 WITHDRAW stock_movements (quantities 5,6,7,8,30) for Aya's smart tools.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JSON_PATH = ROOT / "inventory_system.json"
DB_PATH = ROOT / "inventory.db"

# Exact table names in the required order
TABLES = [
    "departments",
    "items",
    "storage_locations",
    "users",
    "Batches",
    "Action_drafts",
    "stock_movements",
    "Agent_execution_log",
]


def infer_sqlite_type(key: str, value) -> str:
    """Infer a SQLite column type from a Python value / key name."""
    if isinstance(value, bool):
        return "INTEGER"  # SQLite has no native bool; 0/1
    if isinstance(value, int):
        return "INTEGER"
    if isinstance(value, float):
        return "REAL"
    if isinstance(value, (dict, list)):
        return "TEXT"  # nested JSON stored as serialized TEXT
    # strings / None: keep as TEXT; expiry_date and other nullable fields stay nullable
    if isinstance(value, str):
        # ISO-like timestamps/dates are stored as TEXT (SQLite-friendly)
        return "TEXT"
    return "TEXT"


def infer_column_types(rows: list[dict]) -> dict[str, str]:
    """Infer column types from all rows (first non-null wins; bool stays INTEGER)."""
    types: dict[str, str] = {}
    # preserve key order as first seen
    for row in rows:
        for k, v in row.items():
            if k not in types:
                if v is None:
                    types[k] = None  # type: ignore[assignment]
                else:
                    types[k] = infer_sqlite_type(k, v)
            else:
                # upgrade None placeholder if we later see a value
                if types[k] is None and v is not None:
                    types[k] = infer_sqlite_type(k, v)
    # default any still-unknown (all-null) to TEXT (nullable)
    for k, v in types.items():
        if v is None:
            types[k] = "TEXT"
    return types


def sql_value(value):
    """Convert Python value to a SQLite-storable value."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return 1 if value else 0
    return value


def create_table(conn: sqlite3.Connection, table: str, rows: list[dict], extra_columns: dict[str, str] | None = None):
    if not rows:
        raise ValueError(f"No rows for table {table}; cannot infer schema")
    col_types = infer_column_types(rows)
    # add any extra columns (only when requested) while keeping existing names exact
    if extra_columns:
        for k, v in extra_columns.items():
            if k not in col_types:
                col_types[k] = v
    cols_sql = ", ".join(f'"{name}" {ctype}' for name, ctype in col_types.items())
    conn.execute(f'CREATE TABLE "{table}" ({cols_sql})')
    return list(col_types.keys())


def insert_rows(conn: sqlite3.Connection, table: str, columns: list[str], rows: list[dict]):
    placeholders = ", ".join(["?"] * len(columns))
    col_sql = ", ".join(f'"{c}"' for c in columns)
    sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({placeholders})'
    data = []
    for row in rows:
        data.append([sql_value(row.get(col)) for col in columns])
    conn.executemany(sql, data)


def load_data():
    system = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    # Step 1 (inspection): extract routes/endpoints
    routes = []
    for route in system.get("routes", []):
        method = route.get("method")
        endpoint = route.get("endpoint")
        responses = route.get("responses", [])
        body_raw = responses[0].get("body") if responses else None
        parsed = None
        if isinstance(body_raw, str):
            try:
                parsed = json.loads(body_raw)
            except Exception:
                parsed = body_raw
        routes.append({"method": method, "endpoint": endpoint, "body": parsed})
    # Seed data comes from the `data` buckets (authoritative records)
    buckets = {}
    for bucket in system.get("data", []):
        name = bucket["name"]
        value = bucket.get("value", "[]")
        buckets[name] = json.loads(value) if isinstance(value, str) else value
    return system, routes, buckets


def build_db():
    system, routes, buckets = load_data()

    print("== Routes / endpoints (from inventory_system.json) ==")
    for r in routes:
        body = r["body"]
        kind = type(body).__name__
        size = len(body) if isinstance(body, (list, dict, str)) else None
        print(f"  {r['method']:4s} /{r['endpoint']:<20s} -> parsed body type={kind} size={size}")

    # Safety: ensure all required tables exist in buckets
    missing = [t for t in TABLES if t not in buckets]
    if missing:
        raise SystemExit(f"Missing data buckets for tables: {missing}")

    # Re-create DB safely
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        # --- departments ---
        rows = buckets["departments"]
        cols = create_table(conn, "departments", rows)
        insert_rows(conn, "departments", cols, rows)

        # --- items ---
        rows = buckets["items"]
        cols = create_table(conn, "items", rows)
        insert_rows(conn, "items", cols, rows)

        # --- storage_locations (add safe_for_hazardous) ---
        rows = [dict(r) for r in buckets["storage_locations"]]
        for r in rows:
            # 1 (true) for medical storage / LOC002, 0 for main warehouse / LOC001
            is_safe = (
                r.get("location_code") == "LOC002"
                or str(r.get("location_name", "")).lower() == "medical storage"
            )
            r["safe_for_hazardous"] = 1 if is_safe else 0
        cols = create_table(conn, "storage_locations", rows, extra_columns={"safe_for_hazardous": "INTEGER"})
        insert_rows(conn, "storage_locations", cols, rows)

        # --- users (exact table name as in JSON / Aya schema) ---
        rows = buckets["users"]
        cols = create_table(conn, "users", rows)
        insert_rows(conn, "users", cols, rows)

        # --- Batches ---
        rows = buckets["Batches"]
        cols = create_table(conn, "Batches", rows)
        insert_rows(conn, "Batches", cols, rows)

        # --- Action_drafts ---
        rows = buckets["Action_drafts"]
        cols = create_table(conn, "Action_drafts", rows)
        insert_rows(conn, "Action_drafts", cols, rows)

        # --- stock_movements (keep existing, append 5 WITHDRAW rows) ---
        rows = [dict(r) for r in buckets["stock_movements"]]
        # Append 5 sample withdrawal records referencing valid existing records.
        # Items: 1 laptop/piece, 2 printer/piece, 3 paper/box
        # Batches: 1->item1/loc1, 2->item2/loc1, 3->item3/loc2
        # Users: 1-5, Departments: 1-2
        withdrawals = [
            {
                "movement_id": 3,
                "item_id": 1,
                "batch_id": 1,
                "movement_type": "WITHDRAW",
                "quantity": 5,
                "unit": "piece",
                "from_department_id": 1,
                "to_department_id": None,
                "performed_by_user_id": 2,
                "approved_draft_id": None,
                "movement_note": "sample withdrawal for forecasting",
                "movement_at": "2026-12-12T09:00:00",
            },
            {
                "movement_id": 4,
                "item_id": 1,
                "batch_id": 1,
                "movement_type": "WITHDRAW",
                "quantity": 6,
                "unit": "piece",
                "from_department_id": 1,
                "to_department_id": None,
                "performed_by_user_id": 2,
                "approved_draft_id": None,
                "movement_note": "sample withdrawal for forecasting",
                "movement_at": "2026-12-13T09:00:00",
            },
            {
                "movement_id": 5,
                "item_id": 2,
                "batch_id": 2,
                "movement_type": "WITHDRAW",
                "quantity": 7,
                "unit": "piece",
                "from_department_id": 1,
                "to_department_id": None,
                "performed_by_user_id": 1,
                "approved_draft_id": None,
                "movement_note": "sample withdrawal for forecasting",
                "movement_at": "2026-12-14T09:00:00",
            },
            {
                "movement_id": 6,
                "item_id": 3,
                "batch_id": 3,
                "movement_type": "WITHDRAW",
                "quantity": 8,
                "unit": "box",
                "from_department_id": 2,
                "to_department_id": None,
                "performed_by_user_id": 3,
                "approved_draft_id": None,
                "movement_note": "sample withdrawal for forecasting",
                "movement_at": "2026-12-15T09:00:00",
            },
            {
                "movement_id": 7,
                "item_id": 1,
                "batch_id": 1,
                "movement_type": "WITHDRAW",
                "quantity": 30,
                "unit": "piece",
                "from_department_id": 1,
                "to_department_id": None,
                "performed_by_user_id": 2,
                "approved_draft_id": None,
                "movement_note": "anomalous withdrawal spike (sample)",
                "movement_at": "2026-12-16T09:00:00",
            },
        ]
        rows.extend(withdrawals)
        cols = create_table(conn, "stock_movements", rows)
        insert_rows(conn, "stock_movements", cols, rows)

        # --- Agent_execution_log ---
        rows = buckets["Agent_execution_log"]
        cols = create_table(conn, "Agent_execution_log", rows)
        insert_rows(conn, "Agent_execution_log", cols, rows)

        conn.commit()
    finally:
        conn.close()

    print(f"\nCreated database: {DB_PATH}")
    verify_db()


def verify_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
            ).fetchall()
        ]
        print("\n== Tables created ==")
        for t in tables:
            print(f"  - {t}")
        print(f"\nusers table present: {'users' in tables}")

        print("\n== Columns (PRAGMA table_info) and row counts ==")
        for t in tables:
            cols = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
            count = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            col_desc = [(c[1], c[2], bool(c[3]), c[4], bool(c[5])) for c in cols]  # name,type,notnull,default,pk
            print(f"\n[{t}] rows={count}")
            for name, ctype, notnull, default, pk in col_desc:
                print(f"  - {name}: {ctype} notnull={notnull} default={default} pk={pk}")

        print("\n== storage_locations rows (confirm safe_for_hazardous) ==")
        for r in conn.execute('SELECT * FROM "storage_locations" ORDER BY location_id').fetchall():
            print(" ", dict(r))

        print("\n== stock_movements rows (confirm existing + 5 WITHDRAW) ==")
        for r in conn.execute('SELECT * FROM "stock_movements" ORDER BY movement_id').fetchall():
            print(" ", dict(r))

        print("\n== Batches rows (confirm expiry_date NULL preserved) ==")
        for r in conn.execute('SELECT batch_id, batch_code, expiry_date FROM "Batches" ORDER BY batch_id').fetchall():
            print(" ", dict(r))
    finally:
        conn.close()


if __name__ == "__main__":
    build_db()
