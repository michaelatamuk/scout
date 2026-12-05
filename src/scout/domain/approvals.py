"""Approval hashing, actor policy, and state rules."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from .clock import parse_time
from .enums import ApprovalStatus
from .errors import ApprovalRequired, Forbidden, StateError

AGENT_ACTORS = frozenset({"agent", "model", "worker", "system", "scout", "ai", "bot", "scheduler"})


def is_agent(actor: str) -> bool:
    return (actor or "").strip().lower() in AGENT_ACTORS


def require_human(actor: str) -> None:
    if not actor or is_agent(actor):
        raise Forbidden("An agent or service cannot decide an approval; a human action is required.")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def payload_hash(kind: str, payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json({"kind": kind, "payload": payload}).encode("utf-8")).hexdigest()


def content_hash(value: str) -> str:
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def is_expired(expires_at: str | None, now: datetime | None = None) -> bool:
    parsed = parse_time(expires_at)
    if parsed is None:
        return False
    return parsed <= (now or datetime.now(UTC))


def require_executable(status: str, expires_at: str | None) -> None:
    if status != ApprovalStatus.APPROVED.value:
        if status == ApprovalStatus.PENDING.value:
            raise ApprovalRequired("The approval has not been decided yet.")
        raise StateError(f"Cannot execute an approval in status {status!r}.")
    if is_expired(expires_at):
        raise StateError("The approval has expired; request a new one.")


def require_payload_match(expected: str, actual: str) -> None:
    if not expected or expected != actual:
        raise StateError("The approval payload or document content changed; request a new approval.")


def approval_summary(approval: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": approval.get("id"),
        "kind": approval.get("kind"),
        "status": approval.get("status"),
        "title": approval.get("title"),
        "summary": approval.get("summary"),
        "preview_md": approval.get("preview_md"),
        "risk_notes": approval.get("risk_notes", []),
        "payload_hash": approval.get("payload_hash"),
        "requested_by": approval.get("requested_by"),
        "expires_at": approval.get("expires_at"),
        "created_at": approval.get("created_at"),
        "decided_at": approval.get("decided_at"),
        "decided_by": approval.get("decided_by"),
        "executed_at": approval.get("executed_at"),
        "links": {
            "job_id": approval.get("job_id"),
            "application_id": approval.get("application_id"),
            "document_id": approval.get("document_id"),
        },
    }
