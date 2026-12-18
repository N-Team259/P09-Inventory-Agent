"""Online LLM API wrapper.

This is a small scaffold: it supports the OpenAI-compatible chat-completions shape
used by the configured endpoint. The API key is read from .env via settings and is
never logged or returned.
"""

from __future__ import annotations

from typing import Any

import httpx

from ..config import settings


class LLMError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(settings.llm_base_url)


async def chat_completion(messages: list[dict[str, str]], *, timeout: float | None = None) -> str:
    """Return the assistant text. Raises LLMError on configuration/HTTP issues."""
    if not settings.llm_base_url:
        raise LLMError(
            "LLM is not configured. Set LLM_BASE_URL (and LLM_API_KEY if required) in .env."
        )

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": 0.2,
    }

    try:
        async with httpx.AsyncClient(timeout=timeout or settings.llm_timeout_seconds) as client:
            resp = await client.post(settings.llm_base_url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except httpx.TimeoutException as e:
        raise LLMError("LLM request timed out.") from e
    except httpx.HTTPStatusError as e:
        # Do not leak response bodies that might contain sensitive info.
        raise LLMError(f"LLM request failed with status {e.response.status_code}.") from e
    except Exception as e:
        raise LLMError("LLM request failed.") from e

    try:
        return (data["choices"][0]["message"]["content"] or "").strip()
    except Exception as e:
        raise LLMError("LLM response format was not recognized.") from e
