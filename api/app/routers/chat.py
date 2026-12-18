from __future__ import annotations

from fastapi import APIRouter, Depends

from ..agent.loop import run_agent
from ..auth import Actor, get_actor
from ..schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, actor: Actor = Depends(get_actor)) -> ChatResponse:
    # Prefer explicit payload identity, fall back to authenticated actor.
    user_id = payload.user_id if payload.user_id is not None else actor.user_id
    role = payload.role or actor.role
    return await run_agent(
        message=payload.message,
        user_id=user_id,
        role=role,
        warehouse_id=payload.warehouse_id,
    )


@router.get("/history")
def history(actor: Actor = Depends(get_actor)) -> dict:
    """Scaffold: history can be backed by agent_execution_log / chat table later."""
    _ = actor
    return {"messages": [], "note": "Chat history persistence is not implemented in this scaffold."}
