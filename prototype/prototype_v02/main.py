from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv

ENV_FILE = BASE_DIR.parent / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

import uvicorn

from app import app
from repository import init_db


def main() -> None:
    init_db()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
