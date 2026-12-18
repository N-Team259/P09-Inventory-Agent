"""
Registry of the 5 smart tools the agent is allowed to call.

The agent must ONLY use these tools (role plan / NFR-03). Real implementations
live in tools/smart_tools.py (owner: Aya). This registry provides a stable
interface and per-tool timeout metadata so the backend/agent loop can integrate
now and swap in real logic without API changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from ..config import settings


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    timeout_seconds: float
    handler: Callable[[dict[str, Any]], dict[str, Any]]


def _not_implemented(tool: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "not_implemented",
        "tool": tool,
        "message": (
            f"Tool '{tool}' is registered but not implemented yet. "
            "Implement it in tools/smart_tools.py and wire it in app.agent.tool_registry."
        ),
        "input_echo": payload,
    }


def _smart_balancing(payload: dict[str, Any]) -> dict[str, Any]:
    return _not_implemented("smart_balancing", payload)


def _contextual_forecast(payload: dict[str, Any]) -> dict[str, Any]:
    return _not_implemented("contextual_forecast", payload)


def _detect_anomalies(payload: dict[str, Any]) -> dict[str, Any]:
    return _not_implemented("detect_anomalies", payload)


def _arrange_fefo(payload: dict[str, Any]) -> dict[str, Any]:
    return _not_implemented("arrange_fefo", payload)


def _choose_storage(payload: dict[str, Any]) -> dict[str, Any]:
    return _not_implemented("choose_storage", payload)


def _spec(name: str, description: str, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=description,
        timeout_seconds=settings.tool_timeout_seconds,
        handler=handler,
    )


TOOL_REGISTRY: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in [
        _spec(
            "smart_balancing",
            "Identify shortages/surpluses across departments and propose internal transfers.",
            _smart_balancing,
        ),
        _spec(
            "contextual_forecast",
            "Estimate upcoming consumption based on historical usage and a change factor.",
            _contextual_forecast,
        ),
        _spec(
            "detect_anomalies",
            "Review withdrawals and flag unusually large movements (e.g., >2x average).",
            _detect_anomalies,
        ),
        _spec(
            "arrange_fefo",
            "Sort batches by earliest expiry (FEFO) and warn when stock may expire before use.",
            _arrange_fefo,
        ),
        _spec(
            "choose_storage",
            "Select a suitable available storage location based on cooling/safety constraints.",
            _choose_storage,
        ),
    ]
}


def get_tool(name: str) -> ToolSpec | None:
    return TOOL_REGISTRY.get(name)


def list_tools() -> list[dict[str, Any]]:
    return [
        {
            "name": t.name,
            "description": t.description,
            "timeout_seconds": t.timeout_seconds,
        }
        for t in TOOL_REGISTRY.values()
    ]
