from __future__ import annotations

import json
import sqlite3

import pytest

import agent
import llm
import repository
from tools import contextual_forecast, run_tool, smart_balancing


def test_database_schema_seed_and_trigger(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()
    conn = repository.connect()
    try:
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")} - {"sqlite_sequence"}
        assert tables == {
            "departments", "items", "batches", "stock_movements",
            "storage_locations", "users", "action_drafts", "agent_execution_log",
        }
        assert conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 4
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 40
        assert conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0] == 40
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
        triggers = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        assert "trg_movements_require_approved_draft" in triggers
        assert "trg_batches_require_approved_movement" in triggers

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO stock_movements
                   (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
                   VALUES ('TRANSFER_OUT', 'EL-001', 'B-EL-001', 1, 'D02', 'D04', NULL, '2026-11-27 00:00:00')"""
            )
        conn.rollback()

        draft_id = repository.create_draft(
            "smart_balancing", {"from_item_code": "EL-001", "to_item_code": "CL-001",
                                "quantity": 1, "from_department": "D02", "to_department": "D04"}, 1)
        with pytest.raises(sqlite3.IntegrityError) as exc:
            conn.execute(
                """INSERT INTO stock_movements
                   (movement_type, item_code, batch_code, quantity, from_department, to_department, draft_id, created_at)
                   VALUES ('TRANSFER_OUT', 'EL-001', 'B-EL-001', 1, 'D02', 'D04', ?, '2026-11-27 00:00:00')""",
                (draft_id,),
            )
        assert "اعتماد" in str(exc.value)
        conn.rollback()
    finally:
        conn.close()


def test_tools_valid_and_invalid_inputs():
    balances = [
        {"department_code": "D04", "department_name": "مختبرات", "item_code": "CL-001",
         "name": "كابل", "quantity": 2, "unit": "لفة", "reorder_point": 6},
        {"department_code": "D02", "department_name": "إلكترونيات", "item_code": "EL-001",
         "name": "كابل", "quantity": 24, "unit": "لفة", "reorder_point": 8},
    ]
    result = smart_balancing(balances)
    assert result["status"] == "SUCCESS"
    assert len(result["transfers"]) == 1
    assert result["transfers"][0]["quantity"] == 4

    invalid = smart_balancing([{**balances[0], "quantity": -3}])
    assert invalid["status"] == "VALIDATION_ERROR"
    assert invalid["field"] == "balances[0].quantity"

    missing = smart_balancing([{"department_code": "D01"}])
    assert missing["status"] == "VALIDATION_ERROR"
    assert "name" in missing["field"] or "item_code" in missing["field"]

    good_forecast = contextual_forecast([20, 25, 30, 25], 1.1)
    assert good_forecast["status"] == "SUCCESS"
    assert good_forecast["forecast_next_period"] == 27.5
    bad_forecast = contextual_forecast([20, -1])
    assert bad_forecast["status"] == "VALIDATION_ERROR"
    assert bad_forecast["field"] == "consumption[1]"

    # arrange_fefo مفعّلة الآن (قراءة/تنبيه فقط)
    fefo = run_tool("arrange_fefo", {"batches": [
        {"batch_code": "B2", "remaining_quantity": 5, "expiry_date": "2026-12-01"},
        {"batch_code": "B1", "remaining_quantity": 5, "expiry_date": "2026-06-01"},
    ], "daily_usage": 1})
    assert fefo["status"] == "SUCCESS"
    assert [b["batch_code"] for b in fefo["batches"]] == ["B1", "B2"]

    bad_fefo = run_tool("arrange_fefo", {"batches": [{"batch_code": "B1", "remaining_quantity": 1, "expiry_date": "bad"}], "daily_usage": 1})
    assert bad_fefo["status"] == "VALIDATION_ERROR"
    assert "expiry_date" in bad_fefo["field"]
    assert "YYYY-MM-DD" in bad_fefo["how_to_fix"]

    bad_fefo2 = run_tool("arrange_fefo", {"batches": [{"batch_code": "B1", "remaining_quantity": 1, "expiry_date": None}], "daily_usage": -5})
    assert bad_fefo2["status"] == "VALIDATION_ERROR"
    assert bad_fefo2["field"] == "daily_usage"

    disabled = run_tool("detect_anomalies", {"withdrawals": [1, 2, 3]})
    assert disabled["status"] == "DISABLED"
    unauthorized = run_tool("unknown_tool", {})
    assert unauthorized["status"] == "UNAUTHORIZED"


def test_agent_draft_approval_cycle_and_logging(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()

    calls = {"count": 0}

    def fake_llm(messages, timeout_seconds=20):
        calls["count"] += 1
        if calls["count"] == 1:
            context = messages[-1]["content"]
            # extract the balances JSON array (first JSON array in context)
            decoder = json.JSONDecoder()
            start = context.index("[")
            balances, _ = decoder.raw_decode(context[start:])
            return json.dumps({"action": "tool", "tool": "smart_balancing",
                               "arguments": {"balances": balances}}, ensure_ascii=False)
        return json.dumps({"action": "answer", "reply": "تم تحليل المخزون وإنشاء مسودة نقل."},
                          ensure_ascii=False)

    monkeypatch.setattr(agent, "ask_llm", fake_llm)

    before = {b["item_code"]: b["quantity"] for b in repository.get_balances()}
    outcome = agent.run_agent("هل يوجد نقص في كابلات الشبكة؟", 1, "req-test")
    assert outcome["draft_ids"], "يجب إنشاء مسودة نقل واحدة على الأقل"
    draft_id = outcome["draft_ids"][0]

    state = repository.get_state()
    draft = next(d for d in state["drafts"] if d["id"] == draft_id)
    assert draft["status"] == "PENDING"
    assert any(log["tool_name"] == "smart_balancing" for log in state["logs"])
    assert any(log["tool_name"] == "create_draft" for log in state["logs"])

    conn = repository.connect()
    assert conn.execute("SELECT COUNT(*) FROM stock_movements WHERE draft_id = ?", (draft_id,)).fetchone()[0] == 0
    conn.close()

    with pytest.raises(PermissionError):
        repository.approve_draft(draft_id, 1, "APPROVED")

    approved = repository.approve_draft(draft_id, 2, "APPROVED", "موافقة اختبار")
    assert approved["status"] == "APPROVED"
    assert approved["reviewed_by_user_id"] == 2
    assert approved["reviewed_at"]

    after = {b["item_code"]: b["quantity"] for b in repository.get_balances()}
    payload = json.loads(draft["payload_json"])
    qty = payload["quantity"]
    assert after[payload["from_item_code"]] == before[payload["from_item_code"]] - qty
    assert after[payload["to_item_code"]] == before[payload["to_item_code"]] + qty

    conn = repository.connect()
    movements = conn.execute(
        "SELECT movement_type, quantity FROM stock_movements WHERE draft_id = ? ORDER BY id", (draft_id,)
    ).fetchall()
    assert [m["movement_type"] for m in movements] == ["TRANSFER_OUT", "TRANSFER_IN"]
    assert all(float(m["quantity"]) == qty for m in movements)
    reviewed = conn.execute(
        "SELECT status, reviewed_by_user_id, reviewed_at FROM action_drafts WHERE id = ?", (draft_id,)
    ).fetchone()
    assert reviewed["status"] == "APPROVED"
    assert reviewed["reviewed_by_user_id"] == 2
    conn.close()

    rejected_id = repository.create_draft(
        "smart_balancing", {"from_item_code": "EL-002", "to_item_code": "CL-002",
                            "quantity": 1, "from_department": "D02", "to_department": "D04"}, 1)
    rejected = repository.approve_draft(rejected_id, 2, "REJECTED", "مرفوض في الاختبار")
    assert rejected["status"] == "REJECTED"
    conn = repository.connect()
    assert conn.execute("SELECT COUNT(*) FROM stock_movements WHERE draft_id = ?", (rejected_id,)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM agent_execution_log").fetchone()[0] >= 3
    conn.close()


def test_parse_agent_json_strips_promotional_links():
    raw = '{"action":"answer","reply":"لا يوجد نقص حالياً. https://spam.example/route"}'
    data = llm.parse_agent_json(raw)
    assert data["action"] == "answer"
    assert data["reply"] == "لا يوجد نقص حالياً."

def test_user_cannot_approve_draft(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()
    draft_id = repository.create_draft(
        "smart_balancing",
        {"from_item_code": "EL-001", "to_item_code": "CL-001", "quantity": 1,
         "from_department": "D02", "to_department": "D04", "item_name": "x", "unit": "u"},
        1,
    )
    # المستخدم 1 دوره USER (ليس APPROVER) => يجب الرفض
    with pytest.raises(Exception) as exc:
        repository.approve_draft(draft_id, 1, "APPROVED", "محاولة غير مصرح بها")
    assert "APPROVER" in str(exc.value) or "صلاحية" in str(exc.value)
    # تأكيد أن المسودة ما زالت PENDING ولم يتغير شيء
    draft = next(d for d in repository.get_state()["drafts"] if d["id"] == draft_id)
    assert draft["status"] == "PENDING"


def test_agent_max_loops_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()

    def looping_llm(messages, timeout_seconds=20):
        # يعيد أداة غير مفعلة بشكل متكرر ليستهلك الدورات
        return json.dumps({"action": "tool", "tool": "detect_anomalies", "arguments": {"withdrawals": [1, 2, 3]}}, ensure_ascii=False)

    monkeypatch.setattr(agent, "ask_llm", looping_llm)
    outcome = agent.run_agent("حلل السحوبات", 1, "req-loop")
    assert outcome.get("error") == "max_loops"
    assert "5" in outcome["reply"] or "الحد الأقصى" in outcome["reply"]
    # تأكد أن السجل يحتوي MAX_LOOPS_GUARD
    logs = repository.get_state()["logs"]
    assert any(l["tool_name"] == "MAX_LOOPS_GUARD" for l in logs)


def test_fallback_mode_when_all_llm_providers_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()

    def failing_llm(messages, timeout_seconds=20):
        raise RuntimeError("all providers down")

    monkeypatch.setattr(agent, "ask_llm", failing_llm)
    # سؤال يحتوي كلمة مفتاحية "نقص" => يجب أن يشغل الوضع الاحتياطي ويستدعي أداة مباشرة
    outcome = agent.run_agent("هل يوجد نقص في المخزون؟", 1, "req-fallback")
    assert outcome.get("mode") == "fallback"
    assert "وضع احتياطي" in outcome["reply"]
    assert "smart_balancing" in outcome["reply"] or "الأداة" in outcome["reply"]
    # يجب أن يُسجل أن هناك LLM_ERROR ثم fallback
    logs = repository.get_state()["logs"]
    assert any(l["status"] == "LLM_ERROR" for l in logs)
    assert any(l["status"] == "FALLBACK" or l["tool_name"] == "fallback_answer" for l in logs)


def test_report_contains_questions_tools_and_drafts(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()

    # simulate a logged user message + tool call + draft
    repository.log_execution("r1", "s1", 0, "user_message", {"message": "سؤال اختبار", "user_id": 1, "user_role": "USER"}, {"received": True}, "RECEIVED", 0)
    repository.log_execution("r1", "s1", 1, "smart_balancing", {"balances": []}, {"status": "SUCCESS", "transfers": []}, "SUCCESS", 12.3)
    draft_id = repository.create_draft("smart_balancing", {"from_department": "D02", "to_department": "D04", "from_item_code":"EL-001","to_item_code":"CL-001","item_name": "x", "quantity": 1, "unit": "u"}, 1)
    repository.approve_draft(draft_id, 2, "APPROVED", "ok")

    data = repository.get_report_data()
    assert any(q["message"] == "سؤال اختبار" and q["log_id"] for q in data["questions"])
    assert any(t["tool_name"] == "smart_balancing" and t["log_id"] for t in data["tool_calls"])
    d = next(x for x in data["drafts"] if x["draft_id"] == draft_id)
    assert d["status"] == "APPROVED"
    assert d["reviewed_by_user_id"] == 2
    assert d["reviewed_by_name"]  # مرتبط باسم المستخدم
    assert d["created_at"]



@pytest.mark.parametrize("error,expected_phrase", [
    (RuntimeError("مزوّد LLM رجع HTTP 429: Free limit reached"), "انتظر قليلاً"),
    (RuntimeError("انتهت مهلة الاتصال بالمزوّد المجاني: TimeoutException"), "مهلة الاتصال"),
])
def test_llm_errors_are_arabic_and_technical_detail_stays_in_log(tmp_path, monkeypatch, error, expected_phrase):
    monkeypatch.setattr(repository, "DB_PATH", tmp_path / "inventory.db")
    repository.init_db()

    def failing_llm(messages, timeout_seconds=20):
        raise error

    monkeypatch.setattr(agent, "ask_llm", failing_llm)
    # رسالة عامة لا تطابق كلمات مفتاحية للأدوات => fallback يعطي رسالة عربية واضحة
    outcome = agent.run_agent("مرحبا", 1, "req-error")
    assert outcome.get("reply")
    assert type(error).__name__ not in outcome["reply"]
    assert "HTTP 429" not in outcome["reply"]
    assert "Traceback" not in outcome["reply"]
    # رسالة واضحة للمستخدم (إما fallback أو خطأ عربي)
    assert ("وضع احتياطي" in outcome["reply"]) or (expected_phrase in outcome["reply"])

    logs = repository.get_state()["logs"]
    error_log = next(log for log in logs if log["status"] == "LLM_ERROR")
    detail = json.loads(error_log["output_json"])
    # الرسالة التقنية محفوظة في السجل
    assert type(error).__name__ in detail["technical_detail"]
    assert str(error) in detail["technical_detail"]
    # الرسالة العربية المفهومة محفوظة أيضاً
    assert expected_phrase in detail["user_message"]
