from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "inventory.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

DEPARTMENTS = [
    ("D01", "مخزن المستلزمات العامة", "المواد الاستهلاكية والمستلزمات اليومية"),
    ("D02", "مخزن الإلكترونيات", "المكونات والأجهزة الإلكترونية"),
    ("D03", "مخزن الشحن", "مواد التغليف والشحن"),
    ("D04", "مختبرات الحاسبات", "عتاد الشبكات ومختبرات الطلبة"),
]

USERS = [
    ("demo_user", "سجاد عايد - مستخدم تجريبي", "USER", "ALL"),
    ("demo_approver", "مدير المخزن - مسؤول معتمد", "APPROVER", "ALL"),
]

LOCATIONS = [
    ("LOC-G1", "رف عام D01", "D01", 0, 0, 1),
    ("LOC-G2", "ثلاجة D01", "D01", 1, 0, 1),
    ("LOC-E1", "رف مواد خطرة D02", "D02", 0, 1, 1),
    ("LOC-E2", "رف إلكترونيات D02", "D02", 0, 0, 1),
    ("LOC-S1", "رف تغليف D03", "D03", 0, 0, 1),
    ("LOC-S2", "منطقة شحن D03", "D03", 0, 0, 1),
    ("LOC-L1", "رف مختبر D04", "D04", 0, 0, 1),
    ("LOC-L2", "خزانة أدوات D04", "D04", 0, 0, 1),
]

# (code, name, unit, reorder_point, reorder_qty, abc, initial_qty, expiry_offset_days)
ITEMS = {
    "D01": [
        ("GT-001", "كابل شبكة Cat6 (لفة 305م)", "لفة", 8, 5, "A", 3, None),
        ("GT-002", "ورق طباعة A4", "علبة", 20, 10, "A", 65, None),
        ("GT-003", "كحول تنظيف صناعي 5L", "عبوة", 6, 4, "B", 18, 5),
        ("GT-004", "شريط طاقة ثقيل", "قطعة", 10, 5, "B", 42, None),
        ("GT-005", "لوحة LED 60x60", "قطعة", 8, 5, "B", 30, None),
        ("GT-006", "ورق حراري لطابعات الفواتير", "لفة", 25, 10, "A", 120, None),
        ("GT-007", "قفازات السلامة", "علبة", 10, 5, "C", 40, None),
        ("GT-008", "أقلام سبورة", "عبوة", 12, 6, "C", 55, None),
        ("GT-009", "شريط تغليف 48mm", "لفة", 20, 10, "B", 90, None),
        ("GT-010", "منفذ USB-C", "قطعة", 4, 3, "A", 22, None),
    ],
    "D02": [
        ("EL-001", "كابل شبكة Cat6 (لفة 305م)", "لفة", 8, 5, "A", 24, None),
        ("EL-002", "قرص تخزين NVMe 512GB", "قطعة", 10, 5, "A", 16, None),
        ("EL-003", "موصل RJ45", "عبوة", 5, 5, "A", 15, None),
        ("EL-004", "ذاكرة DDR4 16GB", "قطعة", 5, 4, "A", 9, None),
        ("EL-005", "مجموعة أدوات العقص", "عدة", 6, 3, "B", 18, None),
        ("EL-006", "متحكم Arduino Uno", "قطعة", 10, 5, "A", 32, None),
        ("EL-007", "Raspberry Pi 4", "قطعة", 5, 3, "A", 14, None),
        ("EL-008", "محول HDMI إلى VGA", "قطعة", 8, 4, "C", 25, None),
        ("EL-009", "سائل تنظيف الإلكترونيات", "عبوة", 4, 2, "B", 9, 10),
        ("EL-010", "سويتش شبكة 24 منفذ", "قطعة", 2, 2, "B", 5, None),
    ],
    "D03": [
        ("SH-001", "صندوق شحن متوسط", "قطعة", 200, 100, "A", 140, None),
        ("SH-002", "فقاعات تغليف", "لفة", 20, 10, "A", 12, None),
        ("SH-003", "ملصقات شحن", "لفة", 25, 10, "A", 18, -2),
        ("SH-004", "أكياس توصيل", "عبوة", 30, 15, "A", 45, None),
        ("SH-005", "ماسح باركود يدوي", "قطعة", 5, 3, "B", 16, None),
        ("SH-006", "ملصق هش", "لفة", 10, 5, "C", 34, None),
        ("SH-007", "شريط stretching", "لفة", 10, 5, "B", 28, None),
        ("SH-008", "ميزان طرود 50kg", "قطعة", 3, 2, "B", 6, None),
        ("SH-009", "شريط حراري للملصقات", "لفة", 8, 4, "B", 22, None),
        ("SH-010", "ملصق بطارية ليثيوم", "لفة", 5, 3, "C", 19, None),
    ],
    "D04": [
        ("CL-001", "كابل شبكة Cat6 (لفة 305م)", "لفة", 6, 4, "A", 2, None),
        ("CL-002", "قرص تخزين NVMe 512GB", "قطعة", 10, 5, "A", 4, None),
        ("CL-003", "موصل RJ45", "عبوة", 5, 5, "A", 15, None),
        ("CL-004", "ذاكرة DDR4 16GB", "قطعة", 5, 4, "A", 12, None),
        ("CL-005", "مجموعة أدوات العقص", "عدة", 6, 3, "B", 18, None),
        ("CL-006", "متحكم Arduino Uno", "قطعة", 10, 5, "A", 32, None),
        ("CL-007", "Raspberry Pi 4", "قطعة", 5, 3, "A", 14, None),
        ("CL-008", "منفذ USB-C", "قطعة", 5, 3, "B", 2, None),
        ("CL-009", "سائل تنظيف الإلكترونيات", "عبوة", 4, 2, "B", 9, 7),
        ("CL-010", "سويتش شبكة 24 منفذ", "قطعة", 2, 2, "B", 5, None),
    ],
}

HISTORICAL_OUT = [
    ("CL-001", "2026-08-20 10:00:00", 20),
    ("CL-001", "2026-09-20 10:00:00", 25),
    ("CL-001", "2026-10-20 10:00:00", 30),
    ("CL-001", "2026-11-20 10:00:00", 25),
    ("EL-001", "2026-08-15 09:00:00", 12),
    ("EL-001", "2026-09-15 09:00:00", 15),
    ("EL-001", "2026-10-15 09:00:00", 14),
    ("EL-001", "2026-11-15 09:00:00", 18),
    ("GT-001", "2026-08-10 08:30:00", 5),
    ("GT-001", "2026-09-10 08:30:00", 7),
    ("GT-001", "2026-10-10 08:30:00", 6),
    ("GT-001", "2026-11-10 08:30:00", 8),
]

TRIGGER_SQL = """
CREATE TRIGGER IF NOT EXISTS trg_movements_require_approved_draft
BEFORE INSERT ON stock_movements
FOR EACH ROW
WHEN NEW.movement_type <> 'OPENING_BALANCE'
BEGIN
    SELECT CASE
        WHEN NEW.draft_id IS NULL THEN RAISE(ABORT, 'NFR-02: الحركة تحتاج مسودة معتمدة')
        WHEN NOT EXISTS (
            SELECT 1 FROM action_drafts d
            WHERE d.id = NEW.draft_id AND d.status = 'APPROVED'
        ) THEN RAISE(ABORT, 'NFR-02: لا يمكن تنفيذ حركة قبل اعتماد المسودة')
    END;
END;

CREATE TRIGGER IF NOT EXISTS trg_batches_require_approved_movement
BEFORE UPDATE OF remaining_quantity ON batches
FOR EACH ROW
WHEN NEW.remaining_quantity <> OLD.remaining_quantity
BEGIN
    SELECT CASE
        WHEN NOT EXISTS (
            SELECT 1 FROM stock_movements m
            JOIN action_drafts d ON d.id = m.draft_id
            WHERE m.batch_code = NEW.batch_code AND d.status = 'APPROVED'
        ) THEN RAISE(ABORT, 'NFR-02: تعديل الرصيد يحتاج حركة مرتبطة بمسودة معتمدة')
    END;
END;
"""


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | str = DB_PATH, force: bool = False) -> Path:
    path = Path(db_path)
    if force and path.exists():
        path.unlink()
    if path.exists():
        probe = connect(path)
        try:
            ready = probe.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'items'"
            ).fetchone() is not None
        finally:
            probe.close()
        if ready:
            return path
        path.unlink()

    conn = connect(path)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.executemany("INSERT INTO departments (code, name, description) VALUES (?, ?, ?)", DEPARTMENTS)
    conn.executemany(
        "INSERT INTO users (username, full_name, role, department_scope) VALUES (?, ?, ?, ?)", USERS
    )
    conn.executemany(
        """INSERT INTO storage_locations
           (code, name, department_code, has_cold, safe_for_hazardous, is_available)
           VALUES (?, ?, ?, ?, ?, ?)""",
        LOCATIONS,
    )

    today = date.today()
    batch_rows = []
    opening_rows = []
    item_rows = []
    location_by_dept = {"D01": "LOC-G1", "D02": "LOC-E2", "D03": "LOC-S1", "D04": "LOC-L1"}
    for dept_code, specs in ITEMS.items():
        for code, name, unit, reorder_point, reorder_qty, abc, qty, expiry_offset in specs:
            item_rows.append((code, name, dept_code, unit, reorder_point, reorder_qty, abc))
            expiry = None
            if expiry_offset is not None:
                expiry = (today + timedelta(days=expiry_offset)).isoformat()
            batch_code = f"B-{code}"
            batch_rows.append((batch_code, code, qty, expiry, "2026-09-01", location_by_dept[dept_code]))
            opening_rows.append(("OPENING_BALANCE", code, batch_code, qty, dept_code, None, None, now_iso()))

    conn.executemany(
        """INSERT INTO items
           (item_code, name, department_code, unit, reorder_point, reorder_qty, abc_class)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        item_rows,
    )
    conn.executemany(
        """INSERT INTO batches
           (batch_code, item_code, remaining_quantity, expiry_date, received_date, location_code)
           VALUES (?, ?, ?, ?, ?, ?)""",
        batch_rows,
    )
    conn.executemany(
        """INSERT INTO stock_movements
           (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        opening_rows,
    )
    conn.executemany(
        """INSERT INTO stock_movements
           (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
           VALUES ('OUT', ?, NULL, ?, ?, NULL, NULL, ?)""",
        [(code, qty, "D01" if code.startswith("GT") else "D02" if code.startswith("EL") else "D04", ts)
         for code, ts, qty in HISTORICAL_OUT],
    )
    conn.executescript(TRIGGER_SQL)
    conn.commit()
    conn.close()
    return path
