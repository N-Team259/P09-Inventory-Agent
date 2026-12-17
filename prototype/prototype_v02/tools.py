from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable

ENABLED_TOOLS = {"smart_balancing", "contextual_forecast", "arrange_fefo"}


def _error(field: str, message: str, how_to_fix: str) -> dict[str, Any]:
    return {"status": "VALIDATION_ERROR", "field": field, "message": message, "how_to_fix": how_to_fix}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def smart_balancing(balances: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(balances, list) or not balances:
        return _error("balances", "قائمة الأرصدة فارغة أو غير صحيحة.", "أرسل قائمة بسجلات الأرصدة.")
    required = ("department_code", "department_name", "item_code", "name", "quantity", "unit", "reorder_point")
    for index, row in enumerate(balances):
        if not isinstance(row, dict):
            return _error(f"balances[{index}]", "السجل ليس قاموساً.", "أرسل كل سجل ككائن JSON.")
        for key in required:
            if key not in row:
                return _error(f"balances[{index}].{key}", "الحقل مفقود.", f"أضف الحقل {key} إلى السجل.")
        if not isinstance(row["department_code"], str) or not row["department_code"].strip():
            return _error(f"balances[{index}].department_code", "رمز القسم فارغ.", "حدد رمز قسم صالحاً مثل D01.")
        if not isinstance(row["item_code"], str) or not row["item_code"].strip():
            return _error(f"balances[{index}].item_code", "رمز المادة فارغ.", "حدد رمز مادة صالحاً.")
        if not isinstance(row["name"], str) or not row["name"].strip():
            return _error(f"balances[{index}].name", "اسم المادة فارغ.", "حدد اسم المادة.")
        if not isinstance(row["unit"], str) or not row["unit"].strip():
            return _error(f"balances[{index}].unit", "الوحدة فارغة.", "حدد الوحدة مثل لفة أو قطعة.")
        if not _is_number(row["quantity"]) or row["quantity"] < 0:
            return _error(f"balances[{index}].quantity", "الكمية يجب أن تكون رقماً غير سالب.", "أرسل رقماً أكبر من أو يساوي صفراً.")
        if not _is_number(row["reorder_point"]) or row["reorder_point"] <= 0:
            return _error(f"balances[{index}].reorder_point", "حد إعادة الطلب يجب أن يكون رقماً أكبر من صفر.", "أرسل رقماً موجباً.")

    shortages: list[dict[str, Any]] = []
    surpluses: list[dict[str, Any]] = []
    for row in balances:
        quantity = float(row["quantity"])
        reorder = float(row["reorder_point"])
        if quantity < reorder:
            shortages.append({"department_code": row["department_code"], "item_code": row["item_code"],
                              "name": row["name"], "deficit": round(reorder - quantity, 2), "unit": row["unit"]})
        elif quantity > reorder:
            surpluses.append({"department_code": row["department_code"], "item_code": row["item_code"],
                              "name": row["name"], "surplus": round(quantity - reorder, 2), "unit": row["unit"]})

    transfers: list[dict[str, Any]] = []
    unfulfilled: list[dict[str, Any]] = []
    for shortage in shortages:
        moved = 0.0
        for surplus in surpluses:
            if moved >= shortage["deficit"]:
                break
            if surplus["name"] != shortage["name"] or surplus["department_code"] == shortage["department_code"]:
                continue
            available = surplus["surplus"]
            if available <= 0:
                continue
            qty = round(min(available, shortage["deficit"] - moved), 2)
            if qty <= 0:
                continue
            transfers.append({
                "from_department": surplus["department_code"],
                "to_department": shortage["department_code"],
                "from_item_code": surplus["item_code"],
                "to_item_code": shortage["item_code"],
                "item_name": shortage["name"],
                "quantity": qty,
                "unit": shortage["unit"],
            })
            moved += qty
            surplus["surplus"] = round(surplus["surplus"] - qty, 2)
        if moved < shortage["deficit"]:
            item = {"department_code": shortage["department_code"], "item_code": shortage["item_code"],
                    "name": shortage["name"], "remaining_deficit": round(shortage["deficit"] - moved, 2),
                    "unit": shortage["unit"]}
            unfulfilled.append(item)

    return {
        "status": "SUCCESS",
        "tool": "smart_balancing",
        "shortages": shortages,
        "surpluses": [s for s in surpluses if s["surplus"] > 0],
        "transfers": transfers,
        "unfulfilled_shortages": unfulfilled,
        "message": f"تم تحليل {len(balances)} رصيداً واقتراح {len(transfers)} نقل داخلي للاعتماد.",
    }


def contextual_forecast(consumption: list[float], change_factor: float = 1.0) -> dict[str, Any]:
    if not isinstance(consumption, list) or not consumption:
        return _error("consumption", "قائمة الاستهلاك فارغة.", "أرسل قائمة أرقام تمثل الاستهلاك السابق.")
    for index, value in enumerate(consumption):
        if not _is_number(value) or value < 0:
            return _error(f"consumption[{index}]", "الاستهلاك يجب أن يكون رقماً غير سالب.", "استبدل القيمة برقم موجب أو صفر.")
    if not _is_number(change_factor) or change_factor < 0:
        return _error("change_factor", "عامل التغيّر يجب أن يكون رقماً غير سالب.", "أرسل رقماً مثل 1.0 أو 1.1.")
    average = round(sum(float(v) for v in consumption) / len(consumption), 2)
    forecast = round(average * float(change_factor), 2)
    return {
        "status": "SUCCESS",
        "tool": "contextual_forecast",
        "average_consumption": average,
        "change_factor": float(change_factor),
        "forecast_next_period": forecast,
        "message": f"متوسط الاستهلاك {average}، والتوقع للفترة القادمة {forecast} بعد تطبيق عامل التغيّر.",
    }


def detect_anomalies(withdrawals: list[float]) -> dict[str, Any]:
    if not isinstance(withdrawals, list) or not withdrawals:
        return _error("withdrawals", "قائمة السحوبات فارغة.", "أرسل قائمة أرقام تمثل كميات السحب.")
    for index, value in enumerate(withdrawals):
        if not _is_number(value) or value < 0:
            return _error(f"withdrawals[{index}]", "السحب يجب أن يكون رقماً غير سالب.", "استبدل القيمة برقم موجب أو صفر.")
    average = round(sum(float(v) for v in withdrawals) / len(withdrawals), 2)
    threshold = average * 2
    anomalies = [{"index": i, "quantity": float(v), "threshold": round(threshold, 2)}
                 for i, v in enumerate(withdrawals) if float(v) > threshold]
    warning = "سجل واحد فقط؛ يُستحسن سجلان على الأقل لتحقيق كافٍ." if len(withdrawals) < 2 else ""
    return {
        "status": "SUCCESS",
        "tool": "detect_anomalies",
        "average": average,
        "threshold": round(threshold, 2),
        "anomalies": anomalies,
        "warning": warning,
        "message": f"تم فحص {len(withdrawals)} سحباً وكشف {len(anomalies)} سحباً غير معتاد.",
    }


def arrange_fefo(batches: list[dict[str, Any]], daily_usage: float, today: date | None = None) -> dict[str, Any]:
    if not isinstance(batches, list) or not batches:
        return _error("batches", "قائمة الدفعات فارغة.", "أرسل قائمة دفعات.")
    if not _is_number(daily_usage) or daily_usage < 0:
        return _error("daily_usage", "معدل الاستهلاك اليومي يجب أن يكون رقماً غير سالب.", "أرسل رقماً موجباً أو صفراً.")
    current = today or date.today()
    parsed: list[tuple[date | None, dict[str, Any]]] = []
    for index, row in enumerate(batches):
        if not isinstance(row, dict):
            return _error(f"batches[{index}]", "الدفعة ليست قاموساً.", "أرسل كل دفعة ككائن JSON.")
        code = row.get("batch_code")
        if not isinstance(code, str) or not code.strip():
            return _error(f"batches[{index}].batch_code", "رقم الدفعة فارغ.", "أضف رقم دفعة صالحاً.")
        qty = row.get("remaining_quantity")
        if not _is_number(qty) or qty < 0:
            return _error(f"batches[{index}].remaining_quantity", "كمية الدفعة يجب أن تكون رقماً غير سالب.", "أرسل رقماً موجباً أو صفراً.")
        raw_date = row.get("expiry_date")
        expiry: date | None = None
        if raw_date is not None:
            if not isinstance(raw_date, str):
                return _error(f"batches[{index}].expiry_date", "تاريخ الانتهاء يجب أن يكون نصاً أو فارغاً.", "استخدم الصيغة YYYY-MM-DD.")
            try:
                expiry = datetime.strptime(raw_date, "%Y-%m-%d").date()
            except ValueError:
                return _error(f"batches[{index}].expiry_date", "تاريخ الانتهاء غير صحيح.", "استخدم الصيغة YYYY-MM-DD.")
        details = {"batch_code": code, "remaining_quantity": float(qty), "expiry_date": raw_date}
        parsed.append((expiry, details))

    parsed.sort(key=lambda item: (item[0] is None, item[0] or date.max, item[1]["batch_code"]))
    result = []
    for expiry, details in parsed:
        days = (expiry - current).days if expiry is not None else None
        expected = round(float(daily_usage) * days, 2) if days is not None and days > 0 else 0.0
        result.append({**details, "days_remaining": days, "expected_usage_before_expiry": expected,
                       "waste_warning": days is not None and details["remaining_quantity"] > expected})
    return {"status": "SUCCESS", "tool": "arrange_fefo", "batches": result,
            "message": f"تم ترتيب {len(result)} دفعة حسب تاريخ الانتهاء."}


def choose_storage(cold_required: bool, hazardous: bool, locations: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(cold_required, bool):
        return _error("cold_required", "متطلب التبريد يجب أن يكون صحيحاً أو خطأً.", "أرسل true أو false.")
    if not isinstance(hazardous, bool):
        return _error("hazardous", "علامة الخطورة يجب أن تكون صحيحة أو خاطئة.", "أرسل true أو false.")
    if not isinstance(locations, list) or not locations:
        return _error("locations", "قائمة المواقع فارغة.", "أرسل قائمة مواقع تخزين.")
    flags = ("has_cold", "safe_for_hazardous", "is_available")
    for index, row in enumerate(locations):
        if not isinstance(row, dict):
            return _error(f"locations[{index}]", "الموقع ليس قاموساً.", "أرسل كل موقع ككائن JSON.")
        for key in ("code", "name", *flags):
            if key not in row:
                return _error(f"locations[{index}].{key}", "الحقل مفقود.", f"أضف الحقل {key}.")
        if not isinstance(row["code"], str) or not row["code"].strip():
            return _error(f"locations[{index}].code", "رمز الموقع فارغ.", "أضف رمز موقع صالحاً.")
        if not isinstance(row["name"], str) or not row["name"].strip():
            return _error(f"locations[{index}].name", "اسم الموقع فارغ.", "أضف اسم موقع صالحاً.")
        for key in flags:
            if not isinstance(row[key], bool) and row[key] not in (0, 1):
                return _error(f"locations[{index}].{key}", "قيمة الموقع يجب أن تكون منطقية.", "استخدم true/false أو 1/0.")

    for row in locations:
        if cold_required and not bool(row["has_cold"]):
            continue
        if hazardous and not bool(row["safe_for_hazardous"]):
            continue
        if not bool(row["is_available"]):
            continue
        return {"status": "SUCCESS", "tool": "choose_storage",
                "selected_location": {"code": row["code"], "name": row["name"]},
                "message": f"تم اختيار الموقع {row['name']}."}
    return {"status": "NO_MATCH", "tool": "choose_storage", "selected_location": None,
            "message": "لا يوجد موقع متاح يحقق شروط التبريد والسلامة المطلوبة."}


TOOLS: dict[str, Callable[..., dict[str, Any]]] = {
    "smart_balancing": smart_balancing,
    "contextual_forecast": contextual_forecast,
    "detect_anomalies": detect_anomalies,
    "arrange_fefo": arrange_fefo,
    "choose_storage": choose_storage,
}


def run_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name not in TOOLS:
        return {"status": "UNAUTHORIZED", "tool": name,
                "message": f"الأداة {name} غير مسجّلة ضمن الأدوات الخمس المسموح بها."}
    if name not in ENABLED_TOOLS:
        return {"status": "DISABLED", "tool": name,
                "message": f"الأداة {name} مسجّلة لكنها غير مفعّلة في Prototype v0.1."}
    if not isinstance(arguments, dict):
        return _error("arguments", "مدخلات الأداة يجب أن تكون قاموساً.", "أرسل كائن JSON يحتوي على الحقول المطلوبة.")
    try:
        return TOOLS[name](**arguments)
    except TypeError as exc:
        return _error("arguments", f"حقل غير متوقع في مدخلات الأداة: {exc}", "راجع أسماء الحقول المطلوبة للأداة.")
    except Exception as exc:
        return {"status": "ERROR", "tool": name, "message": f"فشل تنفيذ الأداة: {type(exc).__name__}: {exc}"}
