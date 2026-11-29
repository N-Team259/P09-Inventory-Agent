PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    department_code TEXT NOT NULL REFERENCES departments(code),
    unit TEXT NOT NULL,
    reorder_point REAL NOT NULL CHECK (reorder_point >= 0),
    reorder_qty REAL NOT NULL CHECK (reorder_qty > 0),
    abc_class TEXT NOT NULL CHECK (abc_class IN ('A', 'B', 'C'))
);

CREATE TABLE IF NOT EXISTS storage_locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    department_code TEXT NOT NULL REFERENCES departments(code),
    has_cold INTEGER NOT NULL CHECK (has_cold IN (0, 1)),
    safe_for_hazardous INTEGER NOT NULL CHECK (safe_for_hazardous IN (0, 1)),
    is_available INTEGER NOT NULL CHECK (is_available IN (0, 1))
);

CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_code TEXT NOT NULL UNIQUE,
    item_code TEXT NOT NULL REFERENCES items(item_code),
    remaining_quantity REAL NOT NULL CHECK (remaining_quantity >= 0),
    expiry_date TEXT,
    received_date TEXT NOT NULL,
    location_code TEXT NOT NULL REFERENCES storage_locations(code)
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('USER', 'APPROVER')),
    department_scope TEXT NOT NULL DEFAULT 'ALL'
);

CREATE TABLE IF NOT EXISTS action_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_type TEXT NOT NULL CHECK (draft_type IN ('TRANSFER_ORDER')),
    tool_name TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')) DEFAULT 'PENDING',
    created_by_user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL,
    reviewed_by_user_id INTEGER REFERENCES users(id),
    reviewed_at TEXT,
    review_notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    movement_type TEXT NOT NULL CHECK (movement_type IN ('OPENING_BALANCE', 'OUT', 'TRANSFER_OUT', 'TRANSFER_IN')),
    item_code TEXT NOT NULL REFERENCES items(item_code),
    batch_code TEXT REFERENCES batches(batch_code),
    quantity REAL NOT NULL CHECK (quantity > 0),
    from_department TEXT REFERENCES departments(code),
    to_department TEXT REFERENCES departments(code),
    draft_id INTEGER REFERENCES action_drafts(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_execution_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    step_number INTEGER NOT NULL,
    tool_name TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_items_department ON items(department_code);
CREATE INDEX IF NOT EXISTS idx_batches_item ON batches(item_code);
CREATE INDEX IF NOT EXISTS idx_movements_item ON stock_movements(item_code);
CREATE INDEX IF NOT EXISTS idx_logs_request ON agent_execution_log(request_id);
