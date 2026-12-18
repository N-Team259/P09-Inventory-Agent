from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env from repo root (or api/) if present. Never commit secrets.
_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # Database
    db_path: Path = Path(os.getenv("DB_PATH", str(_ROOT / "data" / "inventory.db")))

    # LLM (online API) ? key stays in .env
    llm_base_url: str = os.getenv("LLM_BASE_URL", "").strip()
    llm_model: str = os.getenv("LLM_MODEL", "").strip() or "null"
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))

    # Agent limits (NFR-03)
    agent_max_rounds: int = _int("AGENT_MAX_ROUNDS", 5)
    tool_timeout_seconds: float = float(os.getenv("TOOL_TIMEOUT_SECONDS", "8"))

    # API
    app_name: str = os.getenv("APP_NAME", "P09 Inventory Agent API")
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")


settings = Settings()
