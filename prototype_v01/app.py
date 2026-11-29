from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

import repository
from agent import run_agent

STATIC_PATH = Path(__file__).resolve().parent / "static" / "index.html"

app = FastAPI(title="P09 - N-Team Inventory Agent", docs_url=None, redoc_url=None)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    user_id: int = Field(gt=0)


class ReviewRequest(BaseModel):
    reviewer_user_id: int = Field(gt=0)
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    notes: str = Field(default="", max_length=500)


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(content=STATIC_PATH.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "team": "N-Team", "prototype": "v0.1"}


@app.get("/api/state")
def state() -> dict:
    return repository.get_state()


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="NFR-01: الحقل message مطلوب.")
    try:
        return run_agent(request.message, request.user_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"فشل غير متوقع في الوكيل: {type(exc).__name__}: {exc}")


@app.post("/api/drafts/{draft_id}/review")
def review(draft_id: int, request: ReviewRequest) -> dict:
    user = repository.get_user(request.reviewer_user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="المستخدم المعتمد غير موجود.")
    if user["role"] != "APPROVER":
        raise HTTPException(status_code=403, detail="NFR-02: فقط APPROVER يملك صلاحية الاعتماد أو الرفض.")
    try:
        return repository.approve_draft(draft_id, request.reviewer_user_id, request.decision, request.notes)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
