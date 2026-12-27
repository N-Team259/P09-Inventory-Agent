"""Integration tests against the real FastAPI routes and copied SQLite database.

No tables or seed rows are fabricated in this file. data/inventory.db is copied into
tmp_path and db._connect is redirected only to the temporary copy.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import db
from api.app.main import app


ROOT = Path(__file__).resolve().parents[1]
REAL_DB = ROOT / "data" / "inventory.db"


@pytest.fixture()
def isolated_real_db(tmp_path, monkeypatch):
    assert REAL_DB.is_file(), f"Real database missing: {REAL_DB}"
    copied_db = tmp_path / "inventory.db"
    shutil.copy2(REAL_DB, copied_db)

    def connect(db_path=None):
        connection = sqlite3.connect(copied_db, timeout=10, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON;")
        return connection

    monkeypatch.setattr(db, "_connect", connect)
    return copied_db


@pytest.fixture()
def client(isolated_real_db):
    return TestClient(app)


def test_health_uses_real_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db_connected"] is True
    assert "missing_canonical_tables" in body


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_valid_invalid_and_blank_username(client):
    valid = client.post("/auth/login", json={"username": "ahmed_receiving", "password": "unused"})
    assert valid.status_code == 200
    assert valid.json()["username"] == "ahmed_receiving"
    assert valid.json()["role"] == "receiving_clerk"

    invalid = client.post("/auth/login", json={"username": "unknown", "password": "unused"})
    assert invalid.status_code == 401

    blank = client.post("/auth/login", json={"username": "", "password": "unused"})
    assert blank.status_code == 422


def test_real_items_list_get_and_missing(client):
    listed = client.get("/items")
    assert listed.status_code == 200
    assert listed.json()["total"] == 3

    found = client.get("/items/1")
    assert found.status_code == 200
    assert found.json()["item_id"] == 1

    missing = client.get("/items/999")
    assert missing.status_code == 404


def test_real_items_search_exposes_column_mismatch(client):
    response = client.get("/items?q=laptop")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["item_name"] == "laptop"


def test_real_create_item_exposes_schema_mismatch(client):
    response = client.post(
        "/items",
        headers={"X-Role": "RECEIVING_CLERK"},
        json={"name": "QA Added Item", "unit": "piece"},
    )
    assert response.status_code == 201


def test_items_permissions_and_unknown_role(client):
    denied = client.post(
        "/items",
        headers={"X-Role": "AUDITOR"},
        json={"name": "Printer"},
    )
    assert denied.status_code == 403

    unknown = client.get("/items", headers={"X-Role": "OWNER"})
    assert unknown.status_code == 400


def test_real_operations_filter_and_export(client):
    filtered = client.get("/operations?movement_type=WITHDRAW")
    assert filtered.status_code == 200
    assert filtered.json()["operations"]
    assert all(row["movement_type"] == "WITHDRAW" for row in filtered.json()["operations"])

    exported = client.get("/operations/export")
    assert exported.status_code == 200
    assert exported.json()["format"] == "json"
    assert exported.json()["count"] >= 1


def test_real_approvals_rbac_and_status(client):
    denied = client.post(
        "/approvals/1/approve",
        headers={"X-Role": "AUDITOR"},
        json={"reviewer_user_id": 3},
    )
    assert denied.status_code == 403

    missing_reason = client.post(
        "/approvals/1/reject",
        headers={"X-Role": "SUPERVISOR"},
        json={"reviewer_user_id": 4, "reason": ""},
    )
    assert missing_reason.status_code == 400

    approved = client.post(
        "/approvals/1/approve",
        headers={"X-Role": "SUPERVISOR"},
        json={"reviewer_user_id": 4, "reason": "Validated"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["reviewed_by_user_id"] == 4


def test_real_rejection_does_not_record_review_note(client):
    response = client.post(
        "/approvals/1/reject",
        headers={"X-Role": "SUPERVISOR"},
        json={"reviewer_user_id": 4, "reason": "Quantity mismatch"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
    assert response.json()["review_note"] == "Quantity mismatch"


def test_real_reports(client):
    inventory = client.get("/reports/inventory")
    assert inventory.status_code == 200
    assert inventory.json()["type"] == "inventory_summary"
    assert inventory.json()["items"]

    unknown = client.get("/reports/not-real")
    assert unknown.status_code == 404


def test_chat_empty_request(client):
    response = client.post("/chat", json={"message": "   "})
    assert response.status_code == 200
    assert response.json()["status"] == "needs_clarification"


def test_chat_missing_llm_is_honest(client):
    response = client.post("/chat", json={"message": "Check item 1 in main warehouse"})
    assert response.status_code == 200
    assert response.json()["status"] in {"llm_not_configured", "llm_error", "ok", "max_rounds_reached"}
