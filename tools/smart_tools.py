"""The five smart inventory tools and their JSON data-loading functions.

Keep this file in the same folder as inventory_data.json.
The JSON file is read automatically; no third-party packages are required.
"""

import json
from datetime import date
from pathlib import Path
from statistics import median

DATA_FILE = Path(__file__).with_name("inventory_data.json")


def load_data(file_path=DATA_FILE):
    """Load the data tables exported from the inventory JSON file."""
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            return {"status": "error", "error": "JSON root must be an object."}
        return {"status": "success", "data": data}
    except FileNotFoundError:
        return {"status": "error", "error": f"Data file not found: {file_path}"}
    except json.JSONDecodeError as error:
        return {"status": "error", "error": f"Invalid JSON file: {error}"}


def _tables():
    loaded = load_data()
    if loaded["status"] != "success":
        raise ValueError(loaded["error"])
    return loaded["data"]


def _department_stock(data):
    """Calculate each department's stock from batches and storage locations."""
    departments = data.get("departments", [])
    locations = data.get("storage_locations", [])
    batches = data.get("Batches", [])

    location_to_department = {
        place.get("location_id"): place.get("department_id")
        for place in locations
    }
    stock = {dept.get("department_id"): 0 for dept in departments}

    for batch in batches:
        department_id = location_to_department.get(batch.get("location_id"))
        if department_id in stock:
            quantity = batch.get("remaining_quantity", 0)
            if isinstance(quantity, (int, float)) and quantity >= 0:
                stock[department_id] += quantity

    return {
        dept.get("department_name"): stock.get(dept.get("department_id"), 0)
        for dept in departments
    }


def _withdrawal_movements(data):
    """Return outbound stock movements; RECEIVE and TRANSFER are not withdrawals."""
    outbound_types = {"WITHDRAW", "WITHDRAWAL", "ISSUE", "CONSUME", "DISPATCH"}
    result = []
    for movement in data.get("stock_movements", []):
        movement_type = str(movement.get("movement_type", "")).upper()
        if movement_type in outbound_types:
            result.append({
                "movement_id": movement.get("movement_id"),
                "date": movement.get("movement_at"),
                "quantity": movement.get("quantity"),
            })
    return result


# 1. Smart balancing
def smart_balancing(department_minimums):
    """Compare current department stock with its own minimum.

    department_minimums example: {"Engineering": 10, "medical": 30}
    """
    if not isinstance(department_minimums, dict) or not department_minimums:
        return {"status": "error", "error": "Provide a minimum quantity for each department."}
    if any(not isinstance(v, (int, float)) or v < 0 for v in department_minimums.values()):
        return {"status": "error", "error": "Minimum quantities must be non-negative numbers."}

    try:
        stock = _department_stock(_tables())
    except ValueError as error:
        return {"status": "error", "error": str(error)}

    missing = [name for name in stock if name not in department_minimums]
    if missing:
        return {"status": "error", "error": "Missing minimums for: " + ", ".join(missing)}

    shortages, surpluses = {}, {}
    for department, quantity in stock.items():
        minimum = department_minimums[department]
        if quantity < minimum:
            shortages[department] = minimum - quantity
        elif quantity > minimum:
            surpluses[department] = quantity - minimum

    remaining = surpluses.copy()
    transfers = []
    for receiver, need in shortages.items():
        for sender in remaining:
            amount = min(need, remaining[sender])
            if amount > 0:
                transfers.append({"from": sender, "to": receiver, "quantity": amount})
                need -= amount
                remaining[sender] -= amount
            if need == 0:
                break

    return {
        "department_stock": stock,
        "shortages": shortages,
        "surplus": surpluses,
        "transfers": transfers,
        "status": "success",
    }


# 2. Contextual forecast
def contextual_forecast(monthly_use=None, change=1.0):
    """Forecast next month's consumption using outbound movements if not supplied."""
    if monthly_use is None:
        try:
            monthly_use = [m["quantity"] for m in _withdrawal_movements(_tables())]
        except ValueError as error:
            return {"status": "error", "error": str(error)}
    if not isinstance(monthly_use, (list, tuple)) or not monthly_use:
        return {"status": "error", "error": "No consumption history found in JSON. Provide monthly_use."}
    if any(not isinstance(q, (int, float)) or q < 0 for q in monthly_use):
        return {"status": "error", "error": "Monthly consumption values must be non-negative numbers."}
    if not isinstance(change, (int, float)) or change <= 0:
        return {"status": "error", "error": "Change factor must be greater than zero."}

    average = sum(monthly_use) / len(monthly_use)
    forecast = average * change
    return {
        "average_consumption": round(average, 2),
        "expected_consumption": round(forecast, 2),
        "status": "success",
    }


# 3. Detect anomalies
def detect_anomalies(withdrawals=None):
    """Detect outbound quantities greater than twice the median baseline."""
    if withdrawals is None:
        try:
            withdrawals = _withdrawal_movements(_tables())
        except ValueError as error:
            return {"status": "error", "error": str(error)}
    if not isinstance(withdrawals, (list, tuple)) or not withdrawals:
        return {"status": "error", "error": "No withdrawal movements found in JSON."}

    parsed = []
    for index, item in enumerate(withdrawals):
        if isinstance(item, dict):
            quantity = item.get("quantity")
        else:
            quantity = item
        if not isinstance(quantity, (int, float)) or quantity < 0:
            return {"status": "error", "error": f"Invalid quantity at index {index}."}
        parsed.append((quantity, item))

    baseline = median([quantity for quantity, _ in parsed])
    if baseline == 0:
        positive = [quantity for quantity, _ in parsed if quantity > 0]
        baseline = sum(positive) / len(positive) if positive else 0
    unusual = [item for quantity, item in parsed if quantity > baseline * 2 and quantity > 0]

    return {
        "baseline_withdrawal": round(baseline, 2),
        "average_withdrawal": round(sum(q for q, _ in parsed) / len(parsed), 2),
        "unusual_withdrawals": unusual,
        "status": "success",
    }


# 4. Arrange FEFO
def arrange_fefo(daily_consumption, batches=None):
    """Sort batches by expiry and warn if quantity exceeds expected use before expiry."""
    if not isinstance(daily_consumption, (int, float)) or daily_consumption < 0:
        return {"status": "error", "error": "Daily consumption must be a non-negative number."}
    if batches is None:
        try:
            batches = _tables().get("Batches", [])
        except ValueError as error:
            return {"status": "error", "error": str(error)}
    if not isinstance(batches, list) or not batches:
        return {"status": "error", "error": "No batch data found."}

    today = date.today()
    ordered = []
    no_expiry = []

    for batch in batches:
        if not isinstance(batch, dict):
            return {"status": "error", "error": "Each batch must be a JSON object."}
        batch_id = batch.get("batch_id")
        quantity = batch.get("remaining_quantity")
        expiry_text = batch.get("expiry_date")
        if not isinstance(quantity, (int, float)) or quantity < 0:
            return {"status": "error", "error": f"Invalid quantity for batch {batch_id}."}

        if not expiry_text:
            no_expiry.append({
                "batch_id": batch_id,
                "expiration_date": None,
                "quantity": quantity,
                "warning": "No expiration date",
            })
            continue
        try:
            expiry = date.fromisoformat(str(expiry_text)[:10])
        except ValueError:
            return {"status": "error", "error": f"Invalid expiry date for batch {batch_id}."}

        days_left = (expiry - today).days
        if days_left < 0:
            warning = "Expired"
            expected_use = 0
        else:
            expected_use = days_left * daily_consumption
            warning = "Excess stock before expiry" if quantity > expected_use else None

        ordered.append({
            "batch_id": batch_id,
            "item_id": batch.get("item_id"),
            "location_id": batch.get("location_id"),
            "expiration_date": expiry.isoformat(),
            "quantity": quantity,
            "days_remaining": days_left,
            "expected_consumption_before_expiry": round(expected_use, 2),
            "warning": warning,
        })

    ordered.sort(key=lambda item: item["expiration_date"])
    return {"ordered_batches": ordered + no_expiry, "status": "success"}


# 5. Choose storage
def choose_storage(needs_cold, is_hazardous):
    """Select a suitable location from storage_locations in the JSON data."""
    if not isinstance(needs_cold, bool) or not isinstance(is_hazardous, bool):
        return {"status": "error", "error": "needs_cold and is_hazardous must be True or False."}

    try:
        locations = _tables().get("storage_locations", [])
    except ValueError as error:
        return {"status": "error", "error": str(error)}
    if not locations:
        return {"selected_location": None, "status": "not_found", "message": "No storage locations found."}

    for place in locations:
        if not isinstance(place, dict):
            continue
        is_cold = str(place.get("storage_zone", "")).lower() in {"cold", "refrigerated"}
        is_safe = place.get("safe_for_hazardous", False)
        is_available = place.get("available", True)

        if needs_cold and not is_cold:
            continue
        if is_hazardous and not is_safe:
            continue
        if is_available:
            return {
                "selected_location": place.get("location_name"),
                "location_id": place.get("location_id"),
                "storage_zone": place.get("storage_zone"),
                "status": "success",
            }

    return {
        "selected_location": None,
        "status": "not_found",
        "message": "No storage location meets all requirements.",
    }


if __name__ == "__main__":
    print("Current stock:", _department_stock(_tables()))
    print("Smart balancing:", smart_balancing({"Engineering": 10, "medical": 30}))
    print("Contextual forecast:", contextual_forecast())
    print("Anomaly detection:", detect_anomalies())
    print("FEFO:", arrange_fefo(daily_consumption=1))
    print("Storage:", choose_storage(needs_cold=True, is_hazardous=False))
