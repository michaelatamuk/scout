"""Approvals and idempotency keys."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import parse_time, utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class ApprovalRepo(BaseRepo):
    def create(self, fields: dict[str, Any]) -> dict[str, Any]:
        approval_id = fields.get("id") or new_id("apr")
        now = utc_now()
        self.db.execute(
            "INSERT INTO approvals(id, kind, status, title, summary, payload_json, preview_md, risk_notes_json, "
            "payload_hash, requested_by, job_id, application_id, document_id, expires_at, created_at) "
            "VALUES (?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                approval_id,
                fields["kind"],
                fields.get("title", ""),
                fields.get("summary", ""),
                json.dumps(fields.get("payload", {}), ensure_ascii=False, sort_keys=True),
                fields.get("preview_md", ""),
                json.dumps(fields.get("risk_notes", []), ensure_ascii=False),
                fields["payload_hash"],
                fields.get("requested_by", "web-user"),
                fields.get("job_id"),
                fields.get("application_id"),
                fields.get("document_id"),
                fields.get("expires_at"),
                now,
            ),
        )
        return self.get(approval_id) or {}

    def get(self, approval_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM approvals WHERE id = ?", (approval_id,))
        if row is None:
            return None
        approval = self.decode(row, "payload", "risk_notes", "execution_result") or {}
        # Lazily expire.
        if approval.get("status") == "pending":
            expiry = parse_time(str(approval.get("expires_at") or ""))
            from datetime import UTC, datetime

            if expiry and expiry < datetime.now(UTC):
                self.db.execute(
                    "UPDATE approvals SET status = 'expired' WHERE id = ? AND status = 'pending'",
                    (approval_id,),
                )
                approval["status"] = "expired"
        return approval

    def list(self, status: str = "", kind: str = "", limit: int = 100) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT * FROM approvals {where} ORDER BY created_at DESC LIMIT ?",
            (*params, limit),
        )
        return [self.decode(row, "payload", "risk_notes", "execution_result") or {} for row in rows]

    def update(self, approval_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "status",
            "decided_at",
            "decided_by",
            "decision_note",
            "executed_at",
            "execution_result_json",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if "execution_result" in fields:
            values["execution_result_json"] = json.dumps(fields["execution_result"], ensure_ascii=False)
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(f"UPDATE approvals SET {assignments} WHERE id = ?", (*values.values(), approval_id))
        return self.get(approval_id) or {}

    def pending_for_document(self, document_id: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM approvals WHERE document_id = ? AND status IN ('pending','approved') "
            "ORDER BY created_at DESC LIMIT 1",
            (document_id,),
        )
        return self.decode(row, "payload", "risk_notes", "execution_result") if row else None

    # -- idempotency -----------------------------------------------------
    def idempotent_result(self, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM idempotency_keys WHERE scope = ? AND key = ?", (scope, key)
        )
        if row is None:
            return None
        if row["request_hash"] != request_hash:
            return {"_conflict": True}
        if str(row["expires_at"]) < utc_now():
            return None
        return {
            "status_code": int(row["status_code"]),
            "response": json.loads(row["response_json"]),
        }

    def save_idempotent(self, scope: str, key: str, request_hash: str, status_code: int, response: dict[str, Any]) -> None:
        from ...domain.clock import plus_days

        now = utc_now()
        self.db.execute(
            "INSERT INTO idempotency_keys(scope, key, request_hash, status_code, response_json, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(scope, key) DO UPDATE SET request_hash = excluded.request_hash, "
            "status_code = excluded.status_code, response_json = excluded.response_json, created_at = excluded.created_at, "
            "expires_at = excluded.expires_at",
            (
                scope,
                key,
                request_hash,
                status_code,
                json.dumps(response, ensure_ascii=False),
                now,
                plus_days(now, 1),
            ),
        )
