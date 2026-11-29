from __future__ import annotations

import json
import os
import re
import time
from typing import Any

import httpx
from dotenv import load_dotenv

ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(ENV_PATH)

TOOL_TIMEOUT_SECONDS = 5.0
REQUEST_TIMEOUT_SECONDS = 20.0
MAX_OUTPUT_TOKENS = 1200

_URL_PATTERN = re.compile(r"https?://\S+")

def _model_value(value: str) -> str | None:
    return None if value.strip().lower() in ("null", "none", "") else value.strip()


_OVH_CHAT_PATH = "/api/openai_compat/v1/chat/completions"
_OVH_HOSTS = (
    "qwen-3-5-9b",
    "qwen-3-6-27b",
    "qwen-3-8-27b",
)

_ENDPOINTS = [
    {
        "base_url": os.getenv("LLM_BASE_URL", f"https://{_OVH_HOSTS[0]}.endpoints.kepler.ai.cloud.ovh.net{_OVH_CHAT_PATH}"),
        "model": _model_value(os.getenv("LLM_MODEL", "null")),
        "timeout": 6.0,
    },
    *[
        {"base_url": f"https://{host}.endpoints.kepler.ai.cloud.ovh.net{_OVH_CHAT_PATH}",
         "model": None, "timeout": 6.0}
        for host in _OVH_HOSTS[1:]
    ],
    {"base_url": "https://text.pollinations.ai/openai", "model": "openai-fast", "timeout": 10.0},
    {"base_url": "https://api.apiaifree.com/v1/chat/completions", "model": "free-ai", "timeout": 10.0},
]


def _extract_text(response: httpx.Response) -> str:
    data = response.json()
    text = data["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty content")
    return text.strip()


def ask_llm(messages: list[dict[str, str]], timeout_seconds: float = REQUEST_TIMEOUT_SECONDS) -> str:
    if not any(message.get("role") == "system" for message in messages):
        raise ValueError("رسالة النظام مطلوبة قبل استدعاء المزوّد.")

    payload_base = {
        "messages": messages,
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "stream": False,
    }
    deadline = time.monotonic() + max(1.0, min(timeout_seconds, REQUEST_TIMEOUT_SECONDS))
    errors: list[str] = []

    for endpoint in _ENDPOINTS:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            errors.append("انتهت المهلة الزمنية قبل تجربة مزوّد بديل.")
            break
        payload = {"model": endpoint["model"], **payload_base}
        try:
            response = httpx.post(
                endpoint["base_url"],
                json=payload,
                timeout=min(remaining, endpoint["timeout"]),
            )
            if response.status_code == 200:
                return _extract_text(response)
            errors.append(f"{endpoint['base_url']} ⇒ HTTP {response.status_code}: {response.text[:160]}")
        except httpx.TimeoutException as exc:
            errors.append(f"{endpoint['base_url']} ⇒ مهلة اتصال ({type(exc).__name__})")
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            errors.append(f"{endpoint['base_url']} ⇒ {type(exc).__name__}: {exc}")

    raise RuntimeError(" | ".join(errors))


def parse_agent_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    if cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    data = json.loads(cleaned.strip())
    if not isinstance(data, dict):
        raise ValueError("استجابة الوكيل يجب أن تكون كائن JSON.")
    if data.get("action") == "answer" and isinstance(data.get("reply"), str):
        data["reply"] = _URL_PATTERN.sub("", data["reply"]).strip()
    return data
