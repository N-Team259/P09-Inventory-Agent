"""Request completeness checks (no guessing)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ValidationIssue:
    field: str
    message: str
    hint: str


def validate_chat_message(message: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    msg = (message or "").strip()
    if not msg:
        issues.append(
            ValidationIssue(
                field="message",
                message="Message is required.",
                hint="Describe what you need (e.g., 'Check stock for item NET-04 in main warehouse').",
            )
        )
        return issues
    # Heuristic placeholder: flag very ambiguous one-word prompts.
    if len(msg.split()) < 2 and len(msg) < 8:
        issues.append(
            ValidationIssue(
                field="message",
                message="The request is too vague for the agent to act safely.",
                hint="Include the item name/ID and the warehouse/department if relevant.",
            )
        )
    return issues
