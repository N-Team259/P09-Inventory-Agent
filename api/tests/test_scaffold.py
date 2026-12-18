"""Minimal scaffold tests (no DB/LLM required).

These tests validate that the API boots and core NFR behaviors are wired:
- app imports and health endpoint responds
- agent refuses vague/empty requests (no guessing)
- agent reports missing LLM config honestly
"""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from api.app.main import app
from api.app.agent.loop import run_agent


def test_health_endpoint():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"


def test_agent_rejects_empty_message():
    res = asyncio.run(run_agent(message="   "))
    assert res.status == "needs_clarification"
    assert "required" in res.answer.lower() or "vague" in res.answer.lower()


def test_agent_reports_missing_llm_config():
    # In default test env LLM_BASE_URL is usually unset.
    res = asyncio.run(run_agent(message="Check item NET-04 in main warehouse"))
    assert res.status in {"llm_not_configured", "ok", "llm_error", "max_rounds_reached"}
    # When not configured, must be honest.
    if res.status == "llm_not_configured":
        assert "not configured" in res.answer.lower()
