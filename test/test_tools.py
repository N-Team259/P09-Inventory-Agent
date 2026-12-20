"""Unit tests for the five smart inventory tools.

Valid cases exercise the success paths. NFR-01 cases verify that missing,
malformed or type-invalid inputs are rejected with an explicit error status
and a human-readable message rather than silently producing a result.

The tool module is loaded directly from ``tools/smart_tools.py`` and its data
access is stubbed, so these tests do not depend on a local data file or API.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_PATH = PROJECT_ROOT / "tools" / "smart_tools.py"

spec = importlib.util.spec_from_file_location("smart_tools_under_test", TOOLS_PATH)
if spec is None or spec.loader is None:  # pragma: no cover - guard for broken checkout
    raise RuntimeError(f"Cannot load smart tools module from {TOOLS_PATH}")
smart_tools = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = smart_tools
spec.loader.exec_module(smart_tools)


def _success(result):
    """Assert contract-level success and return the result for chaining."""
    assert isinstance(result, dict)
    assert result.get("status") == "success", result
    return result


def _rejected(result, expected_fragment=None):
    """Assert NFR-01 rejection: error status plus a non-empty clear message."""
    assert isinstance(result, dict)
    assert result.get("status") == "error", result
    message = result.get("error")
    assert isinstance(message, str) and message.strip(), result
    if expected_fragment is not None:
        assert expected_fragment.lower() in message.lower(), result
    return result


@pytest.fixture
def data():
    """Small, self-contained inventory dataset in the tools' expected shape."""
    return {
        "departments": [
            {
                "department_id": 1,
                "department_name": "Engineering",
                "description": "Engineering Department",
            },
            {
                "department_id": 2,
                "department_name": "medical",
                "description": "Medical Department",
            },
        ],
        "storage_locations": [
            {
                "location_id": 10,
                "department_id": 1,
                "location_name": "main warehouse",
                "storage_zone": "normal",
                "available": True,
                "safe_for_hazardous": False,
            },
            {
                "location_id": 20,
                "department_id": 2,
                "location_name": "cold room",
                "storage_zone": "cold",
                "available": False,
                "safe_for_hazardous": True,
            },
            {
                "location_id": 30,
                "department_id": 2,
                "location_name": "occupied cold room",
                "storage_zone": "refrigerated",
                "available": False,
                "safe_for_hazardous": True,
            },
            {
                "location_id": 40,
                "department_id": 2,
                "location_name": "hazard store",
                "storage_zone": "normal",
                "available": True,
                "safe_for_hazardous": True,
            },
        ],
        "Batches": [
            {
                "batch_id": "B1",
                "item_id": "NET-04",
                "location_id": 10,
                "expiry_date": (date.today() + timedelta(days=10)).isoformat(),
                "remaining_quantity": 15,
            },
            {
                "batch_id": "B2",
                "item_id": "NET-04",
                "location_id": 10,
                "expiry_date": (date.today() + timedelta(days=40)).isoformat(),
                "remaining_quantity": 12,
            },
        ],
        "stock_movements": [
            {"movement_id": "M1", "movement_type": "RECEIVE", "quantity": 100},
            {"movement_id": "M2", "movement_type": "WITHDRAW", "quantity": 5},
            {"movement_id": "M3", "movement_type": "ISSUE", "quantity": 6},
            {"movement_id": "M4", "movement_type": "CONSUME", "quantity": 7},
            {"movement_id": "M5", "movement_type": "DISPATCH", "quantity": 8},
            {"movement_id": "M6", "movement_type": "WITHDRAWAL", "quantity": 30},
        ],
    }


@pytest.fixture
def loaded_data(monkeypatch, data):
    """Replace file/API access with deterministic in-memory tables."""
    monkeypatch.setattr(smart_tools, "_tables", lambda: data)
    return data


# ---------------------------------------------------------------------------
# Data loading / adapter error paths
# ---------------------------------------------------------------------------


def test_load_data_reads_json_object(tmp_path):
    payload = {"departments": [{"department_id": 1}]}
    path = tmp_path / "inventory_data.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    result = _success(smart_tools.load_data(path))
    assert result["data"] == payload


def test_load_data_rejects_missing_file(tmp_path):
    _rejected(smart_tools.load_data(tmp_path / "missing.json"), "not found")


def test_load_data_rejects_invalid_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not-json", encoding="utf-8")
    _rejected(smart_tools.load_data(path), "invalid json")


def test_load_data_rejects_non_object_root(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[]", encoding="utf-8")
    _rejected(smart_tools.load_data(path), "root must be an object")


# ---------------------------------------------------------------------------
# 1. Smart balancing
# ---------------------------------------------------------------------------


def test_smart_balancing_proposes_transfer_for_shortage(loaded_data):
    result = _success(
        smart_tools.smart_balancing({"Engineering": 10, "medical": 9})
    )
    assert result["department_stock"] == {"Engineering": 27, "medical": 0}
    assert result["shortages"] == {"medical": 9}
    assert result["surplus"] == {"Engineering": 17}
    assert result["transfers"] == [
        {"from": "Engineering", "to": "medical", "quantity": 9}
    ]


def test_smart_balancing_reports_balanced_departments(loaded_data):
    result = _success(
        smart_tools.smart_balancing({"Engineering": 27, "medical": 0})
    )
    assert result["shortages"] == {}
    assert result["surplus"] == {}
    assert result["transfers"] == []


@pytest.mark.parametrize(
    "minimums",
    [None, {}, [], {"Engineering": 1}],
    ids=["none", "empty", "wrong-type", "missing-department"],
)
def test_smart_balancing_rejects_bad_minimums(loaded_data, minimums):
    _rejected(smart_tools.smart_balancing(minimums))


@pytest.mark.parametrize("minimum", [-1, "10", None])
def test_smart_balancing_rejects_invalid_minimum_value(loaded_data, minimum):
    _rejected(
        smart_tools.smart_balancing({"Engineering": minimum, "medical": 0}),
        "non-negative",
    )


# ---------------------------------------------------------------------------
# 2. Contextual forecast
# ---------------------------------------------------------------------------


def test_contextual_forecast_with_supplied_history():
    result = _success(smart_tools.contextual_forecast([2, 4, 6], change=1.5))
    assert result == {
        "average_consumption": 4.0,
        "expected_consumption": 6.0,
        "status": "success",
    }


def test_contextual_forecast_uses_outbound_movements_from_data(loaded_data):
    result = _success(smart_tools.contextual_forecast())
    # Only WITHDRAW / ISSUE / CONSUME / DISPATCH are consumption: 5+6+7+8+30.
    assert result["average_consumption"] == 11.2
    assert result["expected_consumption"] == 11.2


@pytest.mark.parametrize(
    "monthly_use",
    [[], None, "5", -1, [10, -2], [10, "x"]],
    ids=["empty", "none", "string", "negative", "mixed-negative", "mixed-type"],
)
def test_contextual_forecast_rejects_invalid_history(monthly_use):
    _rejected(smart_tools.contextual_forecast(monthly_use))


@pytest.mark.parametrize("change", [0, -1, "1.5", None])
def test_contextual_forecast_rejects_invalid_change_factor(change):
    _rejected(
        smart_tools.contextual_forecast([1, 2, 3], change=change),
        "change factor",
    )


def test_contextual_forecast_reports_missing_history(monkeypatch):
    monkeypatch.setattr(smart_tools, "_tables", lambda: {"stock_movements": []})
    _rejected(smart_tools.contextual_forecast(), "no consumption history")


# ---------------------------------------------------------------------------
# 3. Detect anomalies
# ---------------------------------------------------------------------------


def test_detect_anomalies_flags_outlier():
    withdrawals = [
        {"movement_id": 1, "quantity": 10},
        {"movement_id": 2, "quantity": 11},
        {"movement_id": 3, "quantity": 12},
        {"movement_id": 4, "quantity": 100},
    ]
    result = _success(smart_tools.detect_anomalies(withdrawals))
    assert result["baseline_withdrawal"] == 11.5
    assert result["average_withdrawal"] == 33.25
    assert result["unusual_withdrawals"] == [withdrawals[3]]


def test_detect_anomalies_accepts_bare_quantities():
    result = _success(smart_tools.detect_anomalies([1, 2, 2, 20]))
    assert result["unusual_withdrawals"] == [20]


def test_detect_anomalies_handles_zero_baseline():
    result = _success(smart_tools.detect_anomalies([0, 0, 10]))
    assert result["baseline_withdrawal"] == 10
    assert result["unusual_withdrawals"] == []


def test_detect_anomalies_uses_outbound_movements_from_data(loaded_data):
    result = _success(smart_tools.detect_anomalies())
    assert result["baseline_withdrawal"] == 7
    assert [item["movement_id"] for item in result["unusual_withdrawals"]] == ["M6"]


@pytest.mark.parametrize(
    "withdrawals",
    [[], None, "10", [10, -1], [{"quantity": "x"}]],
    ids=["empty", "none", "string", "negative", "bad-dict"],
)
def test_detect_anomalies_rejects_invalid_withdrawals(withdrawals):
    _rejected(smart_tools.detect_anomalies(withdrawals))


def test_detect_anomalies_reports_missing_movements(monkeypatch):
    monkeypatch.setattr(smart_tools, "_tables", lambda: {"stock_movements": []})
    _rejected(smart_tools.detect_anomalies(), "no withdrawal movements")


# ---------------------------------------------------------------------------
# 4. Arrange FEFO
# ---------------------------------------------------------------------------


def test_arrange_fefo_sorts_batches_and_flags_excess(loaded_data):
    result = _success(smart_tools.arrange_fefo(daily_consumption=1))
    ordered = result["ordered_batches"]
    assert [batch["batch_id"] for batch in ordered] == ["B1", "B2"]
    assert ordered[0]["days_remaining"] == 10
    assert ordered[0]["warning"] == "Excess stock before expiry"
    assert ordered[1]["warning"] is None


def test_arrange_fefo_handles_null_expiry_and_expired_batch():
    batches = [
        {
            "batch_id": "NO-DATE",
            "remaining_quantity": 3,
            "expiry_date": None,
        },
        {
            "batch_id": "EXPIRED",
            "remaining_quantity": 3,
            "expiry_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    ]
    result = _success(smart_tools.arrange_fefo(0, batches))
    ordered = result["ordered_batches"]
    assert ordered[0]["batch_id"] == "EXPIRED"
    assert ordered[0]["warning"] == "Expired"
    assert ordered[0]["expected_consumption_before_expiry"] == 0
    assert ordered[1]["batch_id"] == "NO-DATE"
    assert ordered[1]["warning"] == "No expiration date"


@pytest.mark.parametrize(
    "daily_consumption",
    [-1, "1", None],
    ids=["negative", "string", "none"],
)
def test_arrange_fefo_rejects_invalid_daily_consumption(daily_consumption):
    _rejected(
        smart_tools.arrange_fefo(daily_consumption),
        "daily consumption",
    )


@pytest.mark.parametrize(
    "batches",
    [[], None, "batch", [5], [{"batch_id": "B1", "remaining_quantity": -1}]],
    ids=["empty", "none", "string", "not-object", "negative-quantity"],
)
def test_arrange_fefo_rejects_invalid_batches(batches):
    _rejected(smart_tools.arrange_fefo(1, batches))


def test_arrange_fefo_rejects_invalid_expiry_date():
    batches = [
        {
            "batch_id": "BAD-DATE",
            "remaining_quantity": 1,
            "expiry_date": "not-a-date",
        }
    ]
    _rejected(smart_tools.arrange_fefo(1, batches), "invalid expiry date")


# ---------------------------------------------------------------------------
# 5. Choose storage
# ---------------------------------------------------------------------------


def test_choose_storage_selects_normal_location_for_generic_stock(loaded_data):
    result = _success(smart_tools.choose_storage(False, False))
    assert result["location_id"] == 10


def test_choose_storage_reports_when_no_location_matches(loaded_data):
    # The only other cold storage is occupied; no available cold-only location matches.
    result = smart_tools.choose_storage(needs_cold=True, is_hazardous=False)
    assert result.get("status") == "not_found"
    assert result.get("selected_location") is None
    assert result.get("message")


def test_choose_storage_reports_empty_catalogue(monkeypatch):
    monkeypatch.setattr(smart_tools, "_tables", lambda: {"storage_locations": []})
    result = smart_tools.choose_storage(False, False)
    assert result.get("status") == "not_found"
    assert "no storage locations" in result.get("message", "").lower()


@pytest.mark.parametrize(
    ("needs_cold", "is_hazardous"),
    [(None, False), (False, None), ("yes", False), (False, 1), (1, 0)],
    ids=["cold-none", "hazard-none", "cold-string", "hazard-int", "both-int"],
)
def test_choose_storage_rejects_invalid_flags(needs_cold, is_hazardous):
    _rejected(
        smart_tools.choose_storage(needs_cold, is_hazardous),
        "true or false",
    )


# ---------------------------------------------------------------------------
# Data-file failures surface as NFR-01 errors, never fabricated results
# ---------------------------------------------------------------------------


def test_data_file_error_becomes_tool_error(monkeypatch):
    monkeypatch.setattr(
        smart_tools, "load_data", lambda *_: {"status": "error", "error": "bad data"}
    )
    _rejected(smart_tools.smart_balancing({"Engineering": 1, "medical": 1}), "bad data")
    _rejected(smart_tools.contextual_forecast(), "bad data")
    _rejected(smart_tools.detect_anomalies(), "bad data")
    _rejected(smart_tools.arrange_fefo(1), "bad data")
    _rejected(smart_tools.choose_storage(False, False), "bad data")
