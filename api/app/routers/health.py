from __future__ import annotations

from fastapi import APIRouter

from ..config import settings
from .. import db

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    info: dict = {
        "status": "ok",
        "app": settings.app_name,
        "db_path": str(settings.db_path),
    }
    try:
        with db.get_conn() as conn:
            tables = db.list_tables(conn)
            info["db_connected"] = True
            info["tables"] = tables
            info["missing_canonical_tables"] = db.missing_canonical_tables(conn)
    except Exception as e:
        info["db_connected"] = False
        info["db_error"] = e.__class__.__name__
    return info
