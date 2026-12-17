from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response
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

def _md_escape(v: Any) -> str:
    if v is None:
        return "غير متوفر (null)"
    s = str(v)
    return s.replace("|", "\\|").replace("\n", " ")


def _render_report_md(data: dict) -> str:
    lines = []
    lines.append("# تقرير P09 — N-Team Inventory Agent (Prototype v0.1)")
    lines.append("")
    lines.append(f"- وقت توليد التقرير: `{data.get('generated_at')}` (مصدر: وقت النظام عند التوليد)")
    lines.append("- هذا التقرير للقراءة/الحفظ فقط ولا يعدّل أي رصيد.")
    lines.append("")
    lines.append("## ملاحظات مهمّة (NFR-05)")
    for n in data.get("notes", []):
        lines.append(f"- {n}")
    lines.append("- **نتائج تقديرية:** مخرجات `contextual_forecast` تقديرية وتعتمد على بيانات الاستهلاك المُدخلة.")
    lines.append("- **تنبيه صلاحية:** مخرجات `arrange_fefo` للقراءة والتنبيه فقط ولا تغيّر الرصيد.")
    lines.append("")

    lines.append("## المستخدمون (مرجع الحسابات)")
    lines.append("| user_id | username | full_name | role | department_scope |")
    lines.append("|---:|---|---|---|---|")
    for u in data.get("users", []):
        lines.append(f"| {u.get('id')} | {_md_escape(u.get('username'))} | {_md_escape(u.get('full_name'))} | {_md_escape(u.get('role'))} | {_md_escape(u.get('department_scope'))} |")
    lines.append("")

    lines.append("## أسئلة المستخدم")
    lines.append("| log_id | request_id | الوقت | user_id | اسم المستخدم | الدور | السؤال |")
    lines.append("|---:|---|---|---:|---|---|---|")
    for q in data.get("questions", []):
        lines.append(f"| {q.get('log_id')} | {_md_escape(q.get('request_id'))} | {_md_escape(q.get('created_at'))} | {_md_escape(q.get('user_id'))} | {_md_escape(q.get('user_name'))} | {_md_escape(q.get('user_role'))} | {_md_escape(q.get('message'))} |")
    if not data.get("questions"):
        lines.append("| — | — | — | — | — | — | لا توجد أسئلة مسجلة بعد |")
    lines.append("")

    lines.append("## الأدوات المستخدمة (مدخلات/نتائج)")
    lines.append("> كل صف مرتبط بـ `log_id` (سجل التنفيذ) و`request_id`.")
    lines.append("")
    for t in data.get("tool_calls", []):
        lines.append(f"### سجل log_id={t.get('log_id')} | request_id={_md_escape(t.get('request_id'))} | step={_md_escape(t.get('step_number'))}")
        lines.append(f"- الأداة/الحدث: `{_md_escape(t.get('tool_name'))}` | الحالة: `{_md_escape(t.get('status'))}` | المدة: `{_md_escape(t.get('duration_ms'))}` ms | الوقت: `{_md_escape(t.get('created_at'))}`")
        inp = t.get("input")
        out = t.get("output")
        lines.append(f"- المدخلات (مرتبطة بـ log_id={t.get('log_id')}):")
        lines.append("```json")
        lines.append(json.dumps(inp, ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append(f"- النتيجة (مرتبطة بـ log_id={t.get('log_id')}):")
        lines.append("```json")
        lines.append(json.dumps(out, ensure_ascii=False, indent=2))
        lines.append("```")
        tool = t.get("tool_name")
        if tool == "contextual_forecast":
            lines.append("- **وسم:** نتيجة تقديرية (ليست قيمة واقعية مؤكدة).")
        if tool == "arrange_fefo":
            lines.append("- **وسم:** تنبيه ترتيب صلاحية للقراءة فقط (لا تعديل رصيد).")
        # mark missing data hints
        if isinstance(out, dict) and out.get("status") in {"VALIDATION_ERROR", "ERROR", "TIMEOUT", "LLM_ERROR"}:
            lines.append("- **وسم:** يوجد خطأ/بيانات ناقصة أو فشل تنفيذ — راجع الحقل/الرسالة أعلاه.")
        lines.append("")
    if not data.get("tool_calls"):
        lines.append("_لا توجد سجلات تنفيذ بعد._")
        lines.append("")

    lines.append("## المسودات وقرارات الاعتماد")
    lines.append("| draft_id | النوع | الأداة | الحالة | أنشأها (user_id) | اسم المنشئ | وقت الإنشاء | راجعها (user_id) | اسم المراجع | وقت المراجعة | ملاحظات/سبب | payload |")
    lines.append("|---:|---|---|---|---:|---|---|---:|---|---|---|---|")
    for d in data.get("drafts", []):
        lines.append(
            f"| {d.get('draft_id')} | {_md_escape(d.get('draft_type'))} | {_md_escape(d.get('tool_name'))} | {_md_escape(d.get('status'))} | "
            f"{_md_escape(d.get('created_by_user_id'))} | {_md_escape(d.get('created_by_name'))} | {_md_escape(d.get('created_at'))} | "
            f"{_md_escape(d.get('reviewed_by_user_id'))} | {_md_escape(d.get('reviewed_by_name'))} | {_md_escape(d.get('reviewed_at'))} | "
            f"{_md_escape(d.get('review_notes'))} | `{_md_escape(json.dumps(d.get('payload'), ensure_ascii=False))}` |"
        )
    if not data.get("drafts"):
        lines.append("| — | — | — | — | — | — | — | — | — | — | لا توجد مسودات | — |")
    lines.append("")
    lines.append("---")
    lines.append("تم توليد التقرير تلقائياً من سجلات قاعدة البيانات (agent_execution_log / action_drafts / users).")
    return "\n".join(lines)


@app.get("/api/report")
def report(format: str = "md"):
    data = repository.get_report_data()
    if format == "json":
        return data
    md = _render_report_md(data)
    filename = f"p09-report-{data.get('generated_at','').replace(':','-').replace(' ','_')}.md"
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

