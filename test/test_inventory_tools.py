"""Isolated unit tests and real integration checks for tools/smart_tools.py.

Unit tests use temporary JSON or in-memory fixtures. The integration section deliberately
does not monkeypatch smart_tools._tables, so defects in the repository's real data setup
remain visible.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from tools import smart_tools


@pytest.fixture
def inventory_fixture():
    return {
        "departments": [
            {"department_id": 1, "department_name": "Engineering"},
            {"department_id": 2, "department_name": "medical"},
        ],
        "storage_locations": [
            {
                "location_id": 1,
                "department_id": 1,
                "location_name": "main warehouse",
                "storage_zone": "normal",
                "safe_for_hazardous": False,
                "available": True,
            },
            {
                "location_id": 2,
                "department_id": 2,
                "location_name": "medical storage",
                "storage_zone": "cold",
                "safe_for_hazardous": True,
                "available": True,
            },
        ],
        "Batches": [
            {"batch_id": 1, "item_id": 1, "location_id": 1, "remaining_quantity": 15, "expiry_date": None},
            {"batch_id": 2, "item_id": 2, "location_id": 1, "remaining_quantity": 8, "expiry_date": None},
            {
                "batch_id": 3,
                "item_id": 3,
                "location_id": 2,
                "remaining_quantity": 40,
                "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
            },
        ],
        "stock_movements": [
            {"movement_id": 1, "movement_type": "WITHDRAW", "quantity": 5, "movement_at": "2026-12-12"},
            {"movement_id": 2, "movement_type": "WITHDRAW", "quantity": 6, "movement_at": "2026-12-13"},
            {"movement_id": 3, "movement_type": "WITHDRAW", "quantity": 7, "movement_at": "2026-12-14"},
            {"movement_id": 4, "movement_type": "WITHDRAW", "quantity": 8, "movement_at": "2026-12-15"},
            {"movement_id": 5, "movement_type": "WITHDRAW", "quantity": 30, "movement_at": "2026-12-16"},
        ],
    }


@pytest.fixture(autouse=True)
def isolated_inventory(request, monkeypatch, inventory_fixture):
    if request.node.name != "test_real_repository_smart_tool_data_source":
        monkeypatch.setattr(smart_tools, "_tables", lambda: inventory_fixture)


def test_load_data_accepts_valid_json_temp_file(tmp_path):
    source = tmp_path / "inventory.json"
    source.write_text(json.dumps({"items": []}), encoding="utf-8")
    assert smart_tools.load_data(source)["status"] == "success"


def test_load_data_reports_missing_file(tmp_path):
    result = smart_tools.load_data(tmp_path / "missing.json")
    assert result["status"] == "error"
    assert "Data file not found" in result["error"]


def test_load_data_reports_invalid_json(tmp_path):
    source = tmp_path / "inventory.json"
    source.write_text("{invalid", encoding="utf-8")
    result = smart_tools.load_data(source)
    assert result["status"] == "error"
    assert "Invalid JSON" in result["error"]


def test_smart_balancing_valid_case():
    result = smart_tools.smart_balancing({"Engineering": 20, "medical": 50})
    assert result["status"] == "success"
    assert result["department_stock"] == {"Engineering": 23, "medical": 40}
    assert result["shortages"] == {"medical": 10}
    assert result["surplus"] == {"Engineering": 3}
    assert result["transfers"] == [{"from": "Engineering", "to": "medical", "quantity": 3}]


@pytest.mark.parametrize("minimums", [None, {}, {"Engineering": -1}, {"Engineering": "10"}])
def test_smart_balancing_rejects_invalid_minimums(minimums):
    result = smart_tools.smart_balancing(minimums)
    assert result["status"] == "error"
    assert result["error"]


def test_smart_balancing_rejects_missing_department():
    result = smart_tools.smart_balancing({"Engineering": 10})
    assert result["status"] == "error"
    assert "Missing minimums" in result["error"]


def test_contextual_forecast_valid_case():
    assert smart_tools.contextual_forecast([10, 20, 30], change=1.1) == {
        "average_consumption": 20.0,
        "expected_consumption": 22.0,
        "status": "success",
    }


@pytest.mark.parametrize(
    ("history", "change", "message"),
    [
        ([], 1.0, "No consumption history"),
        ([10, -1], 1.0, "non-negative"),
        ([10], 0, "greater than zero"),
    ],
)
def test_contextual_forecast_rejects_invalid_inputs(history, change, message):
    result = smart_tools.contextual_forecast(history, change)
    assert result["status"] == "error"
    assert message in result["error"]


def test_detect_anomalies_valid_case():
    result = smart_tools.detect_anomalies([5, 6, 7, 8, 30])
    assert result["status"] == "success"
    assert result["baseline_withdrawal"] == 7
    assert result["unusual_withdrawals"] == [30]


@pytest.mark.parametrize(
    ("withdrawals", "message"),
    [
        ([], "No withdrawal movements"),
        ([5, -1], "Invalid quantity"),
        ([5, "bad"], "Invalid quantity"),
    ],
)
def test_detect_anomalies_rejects_invalid_inputs(withdrawals, message):
    result = smart_tools.detect_anomalies(withdrawals)
    assert result["status"] == "error"
    assert message in result["error"]


def test_arrange_fefo_sorts_and_flags_excess_stock():
    batches = [
        {
            "batch_id": 2,
            "item_id": 2,
            "location_id": 1,
            "remaining_quantity": 100,
            "expiry_date": (date.today() + timedelta(days=1)).isoformat(),
        },
        {"batch_id": 1, "item_id": 1, "location_id": 1, "remaining_quantity": 5, "expiry_date": None},
    ]
    result = smart_tools.arrange_fefo(10, batches)
    assert result["status"] == "success"
    assert result["ordered_batches"][0]["batch_id"] == 2
    assert result["ordered_batches"][0]["warning"] == "Excess stock before expiry"
    assert result["ordered_batches"][1]["warning"] == "No expiration date"


def test_arrange_fefo_rejects_negative_consumption_and_invalid_date():
    assert smart_tools.arrange_fefo(-1)["status"] == "error"
    invalid = [{"batch_id": 9, "remaining_quantity": 5, "expiry_date": "not-a-date"}]
    result = smart_tools.arrange_fefo(1, invalid)
    assert result["status"] == "error"
    assert "Invalid expiry date" in result["error"]


def test_choose_storage_valid_cold_hazardous_case():
    result = smart_tools.choose_storage(needs_cold=True, is_hazardous=True)
    assert result["status"] == "success"
    assert result["selected_location"] == "medical storage"


def test_choose_storage_rejects_invalid_types():
    assert smart_tools.choose_storage("yes", False)["status"] == "error"


def test_choose_storage_genuinely_not_found(monkeypatch):
    monkeypatch.setattr(
        smart_tools,
        "_tables",
        lambda: {
            "storage_locations": [
                {
                    "location_id": 1,
                    "location_name": "cold but unsafe",
                    "storage_zone": "cold",
                    "safe_for_hazardous": False,
                    "available": True,
                }
            ]
        },
    )
    result = smart_tools.choose_storage(needs_cold=True, is_hazardous=True)
    assert result["status"] == "not_found"
    assert result["selected_location"] is None


# Real integration section: no monkeypatch of smart_tools._tables here.
def test_real_repository_smart_tool_data_source():
    result = smart_tools.smart_balancing({"Engineering": 10, "medical": 30})
    assert result["status"] == "success"
