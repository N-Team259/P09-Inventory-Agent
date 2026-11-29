from __future__ import annotations

import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any

import repository
from llm import REQUEST_TIMEOUT_SECONDS, TOOL_TIMEOUT_SECONDS, ask_llm, parse_agent_json
from tools import run_tool

MAX_AGENT_LOOPS = 5

SYSTEM_PROMPT = """أنت وكيل P09 لمتابعة المخزون في فريق N-Team. أجب بالعربية فقط.
لا تجيب إلا عن المخزون والأرصدة والنقص والفائض والتنبؤ بأداتين محددتين، وارفض أي موضوع آخر بأدب.
لا تخمّن أبداً: إن نقص اسم المادة أو القسم، اطلب التوضيح صراحةً.
لا تُعد قائمة الأرصدة أو أي جزء منها في إجابتك؛ اذكر الأرقام اللازمة فقط. للأسئلة العامة عن دورك أو طريقة عملك، أجب بجملة عربية قصيرة دون استدعاء أداة.
التزم حرفياً بإخراج JSON فقط, بلا أي نص قبله أو بعده, وبإحدى الصيغتين:
1) {"action":"answer","reply":"الإجابة العربية"}
2) {"action":"tool","tool":"اسم الأداة","arguments":{...}}
الأدوات المسموح استدعاؤها في هذه النسخة: smart_balancing و contextual_forecast فقط.
لا تستدعِ detect_anomalies أو arrange_fefo أو choose_storage.
مخطط smart_balancing: {"balances":[{"department_code":"...","department_name":"...","item_code":"...","name":"...","quantity":0,"unit":"...","reorder_point":0}]}
يجب تمرير قائمة balances كما وردت في رسالة السياق دون تعديل أو اختصار.
مخطط contextual_forecast: {"consumption":[أرقام],"change_factor":رقم}
استخدم فقط الأرقام والنتائج التي تعيدها الأدوات أو ترد في رسالة السياق، ولا تخترع رقماً.
عند وجود مقترح نقل سيعطيك النظام رقم المسودة في رسالة لاحقة؛ اذكر الرقم في إجابتك النهائية وقل إن المسودة بانتظار اعتماد المسؤول.
لا تُنفّذ أي تغيير على المخزون بنفسك.""".replace("\n", " ")


def _log(request_id: str, session_id: str, step: int, tool_name: str,
         input_data: Any, output_data: Any, status: str, duration_ms: float) -> None:
    repository.log_execution(request_id, session_id, step, tool_name,
                             input_data, output_data, status, duration_ms)


def _execute_tool(name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], str, float]:
    start = time.perf_counter()
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(run_tool, name, arguments)
    try:
        result = future.result(timeout=TOOL_TIMEOUT_SECONDS)
    except FuturesTimeoutError:
        executor.shutdown(wait=False, cancel_futures=True)
        return ({"status": "TIMEOUT", "message": f"تجاوزت الأداة {name} مهلة {TOOL_TIMEOUT_SECONDS} ثوانٍ."},
                "TIMEOUT", (time.perf_counter() - start) * 1000)
    except Exception as exc:
        executor.shutdown(wait=False, cancel_futures=True)
        return ({"status": "ERROR", "message": f"فشل تنفيذ الأداة {name}: {type(exc).__name__}: {exc}"},
                "ERROR", (time.perf_counter() - start) * 1000)
    executor.shutdown(wait=False, cancel_futures=True)
    status = str(result.get("status", "UNKNOWN"))
    return result, status, (time.perf_counter() - start) * 1000


def _compact(value: Any, limit: int = 4000) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "...[مختصر]"


def _friendly_llm_error(exc: Exception) -> str:
    detail = f"{type(exc).__name__}: {exc}"
    lowered = detail.lower()
    if "429" in detail or "rate" in lowered or "too many" in lowered:
        return "المزوّد المجاني يستقبل طلبات كثيرة حالياً؛ انتظر قليلاً ثم حاول مجدداً."
    if "503" in detail or "502" in detail or "unavailable" in lowered:
        return "المزوّد المجاني غير متاح لحظياً. حاول مجدداً بعد قليل."
    if "timeout" in lowered or "timed out" in lowered or "deadline" in lowered:
        return "انتهت مهلة الاتصال بالمزوّد المجاني. حاول مجدداً بعد قليل."
    if isinstance(exc, json.JSONDecodeError) or "json" in lowered:
        return "تعذّر فهم ردّ المزوّد؛ لم يُرجع صيغة JSON صالحة. أعد صياغة سؤالك أو حاول مجدداً."
    if "401" in detail or "403" in detail or "permission" in lowered:
        return "رفض المزوّد المجاني الطلب الحالي. راجع إعدادات LLM_BASE_URL أو حاول مجدداً لاحقاً."
    return "تعذّر استكمال الطلب عبر المزوّد المجاني حالياً. حاول مجدداً لاحقاً."


def run_agent(message: str, user_id: int, request_id: str | None = None) -> dict[str, Any]:
    if not isinstance(message, str) or not message.strip():
        return {"reply": "NFR-01: الحقل message مطلوب ولا يمكن أن يكون فارغاً.",
                "error": "field:message", "steps": []}
    user = repository.get_user(user_id)
    if user is None:
        return {"reply": "المستخدم غير موجود في قاعدة البيانات.", "error": "field:user_id", "steps": []}

    request_id = request_id or str(uuid.uuid4())[:12]
    session_id = str(uuid.uuid4())[:12]
    balances = repository.get_balances()
    context = (
        f"سؤال المستخدم: {message.strip()}\n"
        f"دور المستخدم: {user['role']} | نطاق القسم: {user['department_scope']}\n"
        f"قائمة الأرصدة المتاحة للوكيل (استخدمها كما هي مع smart_balancing):\n"
        f"{json.dumps(balances, ensure_ascii=False)}"
    )
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": context}]
    steps: list[dict[str, Any]] = []
    draft_ids: list[int] = []
    deadline = time.monotonic() + REQUEST_TIMEOUT_SECONDS

    for step in range(1, MAX_AGENT_LOOPS + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            reply = "تعذّر إكمال الطلب: تجاوز المهلة الزمنية المسموح بها (03-NFR)."
            _log(request_id, session_id, step, "REQUEST_TIMEOUT", {}, reply, "TIMEOUT", 0.0)
            return {"reply": reply, "request_id": request_id, "session_id": session_id,
                    "steps": steps, "draft_ids": draft_ids, "error": "timeout"}

        try:
            raw = ask_llm(messages, timeout_seconds=min(remaining, REQUEST_TIMEOUT_SECONDS))
        except Exception as exc:
            reply = _friendly_llm_error(exc)
            details = {"user_message": reply, "technical_detail": f"{type(exc).__name__}: {exc}"}
            _log(request_id, session_id, step, "llm_provider", {"message": message.strip()},
                 details, "LLM_ERROR", 0.0)
            return {"reply": reply, "request_id": request_id, "session_id": session_id,
                    "steps": steps, "draft_ids": draft_ids, "error": "llm"}

        try:
            data = parse_agent_json(raw)
        except Exception as exc:
            correction = ("ردّك لم يكن JSON صالحاً. أرسل JSON قصيراً بصيغة answer أو tool فقط، "
                          "دون إعادة قائمة الأرصدة أو أي نص إضافي.")
            steps.append({"step": step, "action": "invalid_json", "status": "INVALID"})
            _log(request_id, session_id, step, "invalid_json", {"raw_length": len(raw)},
                 f"{type(exc).__name__}: {exc}", "INVALID_JSON", 0.0)
            messages.append({"role": "user", "content": correction})
            continue

        action = data.get("action")
        if action == "answer":
            reply = str(data.get("reply", "")).strip()
            if not reply:
                reply = "لم يُرجع الوكيل إجابة صالحة."
            if draft_ids:
                notice = f"مسودة النقل رقم {draft_ids[0]} بانتظار اعتماد المسؤول."
                if notice not in reply and f"المسودة رقم {draft_ids[0]}" not in reply:
                    reply += f"\n\n{notice}"
            _log(request_id, session_id, step, "llm_answer", {}, reply, "SUCCESS", 0.0)
            return {"reply": reply, "request_id": request_id, "session_id": session_id,
                    "steps": steps, "draft_ids": draft_ids}

        if action != "tool":
            correction = "يجب أن تكون الاستجابة JSON بصيغة answer أو tool فقط."
            steps.append({"step": step, "action": "invalid_action", "status": "INVALID"})
            _log(request_id, session_id, step, "invalid_action", data, correction, "INVALID", 0.0)
            messages.append({"role": "user", "content": correction})
            continue

        name = str(data.get("tool", ""))
        arguments = data.get("arguments", {})
        if not isinstance(arguments, dict):
            arguments = {}
        result, status, duration_ms = _execute_tool(name, arguments)
        steps.append({"step": step, "tool": name, "status": status, "duration_ms": round(duration_ms, 2)})
        _log(request_id, session_id, step, name, arguments, result, status, duration_ms)

        if status == "SUCCESS" and name == "smart_balancing":
            transfers = result.get("transfers", [])
            if transfers:
                transfer = transfers[0]
                payload = {key: transfer.get(key) for key in
                           ("from_department", "to_department", "from_item_code", "to_item_code",
                            "item_name", "quantity", "unit")}
                draft_id = repository.create_draft("smart_balancing", payload, user_id)
                draft_ids.append(draft_id)
                note = {"draft_id": draft_id, "status": "PENDING", "note": "لم يتغير الرصيد؛ المسودة بانتظار الاعتماد."}
                _log(request_id, session_id, step, "create_draft", payload, note, "SUCCESS", 0.0)
                messages.append({"role": "user", "content": f"نتيجة الأداة: {_compact(result)}\n{_compact(note)}"})
                continue

        messages.append({"role": "user", "content": f"نتيجة الأداة {name}: {_compact(result)}"})

    reply = (f"تم إيقاف المعالجة بعد الحد الأقصى ({MAX_AGENT_LOOPS} دورات) وفق 03-NFR. "
             "يرجى تحديد القسم والمادة بدقة.")
    _log(request_id, session_id, MAX_AGENT_LOOPS, "MAX_LOOPS_GUARD", {}, reply, "MAX_LOOPS_REACHED", 0.0)
    return {"reply": reply, "request_id": request_id, "session_id": session_id,
            "steps": steps, "draft_ids": draft_ids, "error": "max_loops"}
