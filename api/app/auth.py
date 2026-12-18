"""
Lightweight RBAC scaffold.

Production note: replace header-based identity with real authentication (JWT/session).
For this course prototype we enforce role checks at the API layer (NFR-02) and keep
the interface small so it can be swapped later without touching routers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from fastapi import Header, HTTPException, status

ROLE_RECEIVING = "RECEIVING_CLERK"
ROLE_DISPATCH = "DISPATCH_CLERK"
ROLE_AUDITOR = "AUDITOR"
ROLE_SUPERVISOR = "SUPERVISOR"
ROLE_ADMIN = "ADMIN"

ALL_ROLES = {ROLE_RECEIVING, ROLE_DISPATCH, ROLE_AUDITOR, ROLE_SUPERVISOR, ROLE_ADMIN}


@dataclass
class Actor:
    user_id: int | None
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN


def get_actor(
    x_user_id: int | None = Header(default=None, alias="X-User-Id"),
    x_role: str | None = Header(default=None, alias="X-Role"),
) -> Actor:
    """Resolve the current actor from request headers (scaffold).

    - Missing role defaults to AUDITOR for read-only exploration in local dev.
      Write/approval endpoints still require explicit allowed roles.
    """
    role = (x_role or ROLE_AUDITOR).strip().upper()
    if role not in ALL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "detail": f"Unknown role '{x_role}'.",
                "field": "X-Role",
                "hint": f"Use one of: {', '.join(sorted(ALL_ROLES))}.",
            },
        )
    return Actor(user_id=x_user_id, role=role)


def require_roles(actor: Actor, allowed: Iterable[str]) -> None:
    allowed_set = {r.upper() for r in allowed}
    if actor.role not in allowed_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "detail": "You do not have permission to perform this action.",
                "field": "role",
                "hint": f"Required role: {', '.join(sorted(allowed_set))}.",
            },
        )


def can_view(actor: Actor) -> bool:
    return actor.role in ALL_ROLES


def can_approve(actor: Actor) -> bool:
    # NFR-02: separation of viewing/proposing and approving.
    return actor.role in {ROLE_SUPERVISOR, ROLE_ADMIN}


def can_create_item(actor: Actor) -> bool:
    return actor.role in {ROLE_RECEIVING, ROLE_ADMIN}


def can_dispatch(actor: Actor) -> bool:
    return actor.role in {ROLE_DISPATCH, ROLE_ADMIN}


def can_run_audit(actor: Actor) -> bool:
    return actor.role in {ROLE_AUDITOR, ROLE_SUPERVISOR, ROLE_ADMIN}
