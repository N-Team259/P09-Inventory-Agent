from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["RECEIVING_CLERK", "DISPATCH_CLERK", "AUDITOR", "SUPERVISOR", "ADMIN"]
DraftStatus = Literal["PENDING", "APPROVED", "REJECTED"]


class ORMModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class Department(ORMModel):
    department_id: int | None = None
    name: str | None = None


class Item(ORMModel):
    item_id: int | None = None
    name: str | None = None
    unit: str | None = None
    reorder_limit: float | None = None
    reorder_quantity: float | None = None
    abc_class: str | None = None


class Batch(ORMModel):
    batch_id: int | None = None
    item_id: int | None = None
    department_id: int | None = None
    storage_location_id: int | None = None
    quantity: float | None = None
    expiry_date: str | None = None


class StockMovement(ORMModel):
    movement_id: int | None = None
    item_id: int | None = None
    batch_id: int | None = None
    from_department_id: int | None = None
    to_department_id: int | None = None
    movement_type: str | None = None
    quantity: float | None = None
    created_by_user_id: int | None = None
    created_at: str | None = None


class StorageLocation(ORMModel):
    storage_location_id: int | None = None
    name: str | None = None
    department_id: int | None = None
    zone_type: str | None = None
    is_available: bool | int | None = None


class User(ORMModel):
    user_id: int | None = None
    full_name: str | None = None
    username: str | None = None
    role: Role | str | None = None
    is_active: bool | int | None = None


class ActionDraft(ORMModel):
    draft_id: int | None = None
    action_type: str | None = None
    status: DraftStatus | str | None = None
    created_by_user_id: int | None = None
    reviewed_by_user_id: int | None = None
    payload: dict[str, Any] | str | None = None
    reason: str | None = None
    created_at: str | None = None
    reviewed_at: str | None = None


class AgentExecutionLog(ORMModel):
    log_id: int | None = None
    draft_id: int | None = None
    user_id: int | None = None
    tool_name: str | None = None
    input_json: dict[str, Any] | str | None = None
    output_json: dict[str, Any] | str | None = None
    status: str | None = None
    error_message: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    duration_ms: int | None = None


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    user_id: int
    username: str
    full_name: str | None = None
    role: str
    # NOTE: placeholder token for scaffold; replace with real auth (JWT/session).
    token: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, description="User message for the inventory agent")
    user_id: Optional[int] = None
    role: Optional[str] = None
    warehouse_id: Optional[int] = Field(default=None, description="Department/warehouse scope")


class ToolCallRecord(BaseModel):
    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] | None = None
    status: str = "ok"
    error: str | None = None
    duration_ms: int | None = None


class ChatResponse(BaseModel):
    answer: str
    rounds_used: int = 0
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    draft_id: int | None = None
    status: str = "ok"


class ApprovalDecision(BaseModel):
    reviewer_user_id: int
    reason: Optional[str] = None


class ErrorResponse(BaseModel):
    detail: str
    field: Optional[str] = None
    hint: Optional[str] = None
