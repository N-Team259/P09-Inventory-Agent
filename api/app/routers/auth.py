from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from .. import db
from ..schemas import LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    """Scaffold login: verifies username exists in users table.

    NOTE: Password verification is not implemented because the schema/report does not
    define password storage. Replace with real auth before production.
    """
    try:
        with db.get_conn() as conn:
            if not db.table_exists(conn, "users"):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Users table is not available. Load the SQLite database first.",
                )
            row = conn.execute(
                "SELECT user_id, username, full_name, role, is_active FROM users WHERE lower(username)=lower(?) LIMIT 1",
                (payload.username.strip(),),
            ).fetchone()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Login unavailable: database could not be queried.",
        )

    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")

    user = dict(row)
    if str(user.get("is_active", 1)) in {"0", "False", "false"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")

    # Scaffold token: NOT secure. Exists only to wire frontend; replace with JWT/session.
    token = f"scaffold-{user['user_id']}"
    return LoginResponse(
        user_id=int(user["user_id"]),
        username=str(user["username"]),
        full_name=user.get("full_name"),
        role=str(user.get("role") or "AUDITOR"),
        token=token,
    )
