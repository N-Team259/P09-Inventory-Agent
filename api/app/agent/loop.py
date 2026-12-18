"""
Bounded agent loop (NFR-03).

- Max rounds: settings.agent_max_rounds (default 5)
- Per-tool timeout: ToolSpec.timeout_seconds
- No guessing: completeness is validated before tool/LLM use
- No fabricated fallback results: failures return a clear reason
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any

from ..config import settings
from ..schemas import ChatResponse, ToolCallRecord
from . import llm_client
from .logger import log_tool_execution
from .tool_registry import get_tool, list_tools
from .validator import validate_chat_message

SYSTEM_PROMPT = """You are the P09 Inventory Agent assistant.
You help with inventory tracking for warehouses/labs (departments, items, batches, stock movements, storage locations).
Rules:
- Never guess missing information. Ask the user to clarify.
- You may PROPOSE actions (transfer, reorder suggestion, audit alert, disposal report) but you NEVER approve, purchase, or change balances.
- Only use the provided tools when needed. Do not invent tool results.
- If a request is outside inventory scope, refuse briefly.

Tool-call protocol (scaffold):
- To call a tool, respond with ONLY JSON: {"tool": "<name>", "input": { ... }}
- To answer the user, respond with ONLY JSON: {"final": "<your answer>"}
Available tools will be listed by the system.
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_model_json(text: str) -> dict[str, Any] | None:
    text = (text or "").strip()
    if not text:
        return None
    # direct JSON
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    # fenced or embedded JSON object
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


async def _run_tool_with_timeout(name: str, payload: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
    spec = get_tool(name)
    if spec is None:
        return {"status": "error", "error": f"Unknown tool '{name}'."}

    def _call() -> dict[str, Any]:
        return spec.handler(payload)

    try:
        result = await asyncio.wait_for(asyncio.to_thread(_call), timeout=timeout_seconds)
        if not isinstance(result, dict):
            return {"status": "ok", "result": result}
        return result
    except asyncio.TimeoutError:
        return {
            "status": "timeout",
            "error": f"Tool '{name}' timed out after {timeout_seconds} seconds.",
        }
    except Exception as e:
        return {"status": "error", "error": f"Tool '{name}' failed: {e.__class__.__name__}."}


async def run_agent(
    *,
    message: str,
    user_id: int | None = None,
    role: str | None = None,
    warehouse_id: int | None = None,
) -> ChatResponse:
    issues = validate_chat_message(message)
    if issues:
        issue = issues[0]
        return ChatResponse(
            answer=f"{issue.message} {issue.hint}",
            rounds_used=0,
            tool_calls=[],
            status="needs_clarification",
        )

    tools = list_tools()
    tool_names = {t["name"] for t in tools}
    history: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT + "\nTools: " + json.dumps(tools, ensure_ascii=False)},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "message": message,
                    "user_role": role,
                    "warehouse_id": warehouse_id,
                    "note": "Use tools only when needed. Never guess missing data.",
                },
                ensure_ascii=False,
            ),
        },
    ]

    tool_calls: list[ToolCallRecord] = []

    # If LLM isn't configured, fail honestly (no fabricated answer).
    if not llm_client.is_configured():
        return ChatResponse(
            answer=(
                "The agent is not configured to reach an LLM right now (missing LLM_BASE_URL). "
                "No answer was fabricated. Configure the LLM in .env, or use the tool endpoints directly."
            ),
            rounds_used=0,
            tool_calls=[],
            status="llm_not_configured",
        )

    for round_num in range(1, settings.agent_max_rounds + 1):
        try:
            assistant_text = await llm_client.chat_completion(history)
        except llm_client.LLMError as e:
            return ChatResponse(
                answer=f"Agent could not complete the request: {e}",
                rounds_used=round_num - 1,
                tool_calls=tool_calls,
                status="llm_error",
            )

        parsed = _parse_model_json(assistant_text)
        if parsed and isinstance(parsed.get("final"), str):
            return ChatResponse(
                answer=parsed["final"].strip() or assistant_text,
                rounds_used=round_num,
                tool_calls=tool_calls,
                status="ok",
            )

        if parsed and isinstance(parsed.get("tool"), str):
            tool_name = parsed["tool"]
            tool_input = parsed.get("input") if isinstance(parsed.get("input"), dict) else {}
            if tool_name not in tool_names:
                # Do not guess; report clearly.
                return ChatResponse(
                    answer=f"Agent requested unknown tool '{tool_name}'. No action was taken.",
                    rounds_used=round_num,
                    tool_calls=tool_calls,
                    status="error",
                )

            spec = get_tool(tool_name)
            started = _utc_now()
            t0 = time.perf_counter()
            output = await _run_tool_with_timeout(tool_name, tool_input, spec.timeout_seconds if spec else settings.tool_timeout_seconds)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            finished = _utc_now()

            status = str(output.get("status", "ok"))
            record = ToolCallRecord(
                name=tool_name,
                input=tool_input,
                output=output,
                status=status,
                error=output.get("error"),
                duration_ms=duration_ms,
            )
            tool_calls.append(record)

            log_tool_execution(
                user_id=user_id,
                tool_name=tool_name,
                input_payload=tool_input,
                output_payload=output,
                status=status,
                error_message=output.get("error"),
                started_at=started,
                finished_at=finished,
                duration_ms=duration_ms,
            )

            # Feed tool result back to model for next round.
            history.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
            history.append(
                {
                    "role": "user",
                    "content": json.dumps(
                        {"tool_result": {"name": tool_name, "output": output}},
                        ensure_ascii=False,
                    ),
                }
            )
            continue

        # Plain text or unrecognized format: treat as final answer (safe default).
        return ChatResponse(
            answer=assistant_text.strip() or "No answer was produced.",
            rounds_used=round_num,
            tool_calls=tool_calls,
            status="ok",
        )

    return ChatResponse(
        answer=(
            f"Agent stopped after reaching the maximum of {settings.agent_max_rounds} rounds (NFR-03). "
            "No fabricated result was produced. Please narrow the request or try again."
        ),
        rounds_used=settings.agent_max_rounds,
        tool_calls=tool_calls,
        status="max_rounds_reached",
    )
