"""Settings, secrets, audit, briefs, worker runs, leases, and counts."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import parse_time, utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class OpsRepo(BaseRepo):
    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.db.query_one("SELECT value_json FROM settings WHERE key = ?", (key,))
        if row is None:
            return default
        try:
            return json.loads(row["value_json"])
        except (TypeError, ValueError):
            return default

    def set_setting(self, key: str, value: Any) -> None:
        self.db.execute(
            "INSERT INTO settings(key, value_json, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), utc_now()),
        )

    def all_settings(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for row in self.db.query("SELECT key, value_json FROM settings ORDER BY key"):
            try:
                result[row["key"]] = json.loads(row["value_json"])
            except (TypeError, ValueError):
                result[row["key"]] = row["value_json"]
        return result

    def put_secret(self, name: str, ciphertext: str, hint: str = "") -> None:
        now = utc_now()
        self.db.execute(
            "INSERT INTO secrets(name, ciphertext, hint, created_at, updated_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET ciphertext = excluded.ciphertext, hint = excluded.hint, updated_at = excluded.updated_at",
            (name, ciphertext, hint, now, now),
        )

    def get_secret(self, name: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM secrets WHERE name = ?", (name,))

    def list_secrets(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT name, hint, created_at, updated_at FROM secrets ORDER BY name")

    def delete_secret(self, name: str) -> None:
        self.db.execute("DELETE FROM secrets WHERE name = ?", (name,))

    def audit(
        self,
        *,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str,
        summary: str,
        data: dict[str, Any] | None = None,
        request_id: str = "",
    ) -> None:
        self.db.execute(
            "INSERT INTO audit_log(id, at, actor, action, entity_type, entity_id, summary, data_json, request_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                new_id("audit"),
                utc_now(),
                actor,
                action,
                entity_type,
                entity_id,
                summary,
                json.dumps(data or {}, ensure_ascii=False)[:20_000],
                request_id,
            ),
        )

    def audit_list(self, limit: int = 100, entity_type: str = "", entity_id: str = "") -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if entity_type:
            clauses.append("entity_type = ?")
            params.append(entity_type)
        if entity_id:
            clauses.append("entity_id = ?")
            params.append(entity_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT * FROM audit_log {where} ORDER BY at DESC LIMIT ?", (*params, limit)
        )
        return [self.decode(row, "data") or {} for row in rows]

    def model_call(
        self,
        *,
        provider: str,
        model: str,
        purpose: str,
        prompt_hash: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        latency_ms: int = 0,
        status: str = "ok",
    ) -> None:
        self.db.execute(
            "INSERT INTO model_calls(id, at, provider, model, purpose, prompt_hash, input_tokens, output_tokens, latency_ms, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                new_id("llm"),
                utc_now(),
                provider,
                model,
                purpose,
                prompt_hash,
                input_tokens,
                output_tokens,
                latency_ms,
                status,
            ),
        )

    def save_brief(self, brief_date: str, content_md: str, data: dict[str, Any]) -> dict[str, Any]:
        existing = self.db.query_one("SELECT id FROM daily_briefs WHERE brief_date = ?", (brief_date,))
        if existing:
            self.db.execute(
                "UPDATE daily_briefs SET content_md = ?, data_json = ? WHERE brief_date = ?",
                (content_md, json.dumps(data, ensure_ascii=False), brief_date),
            )
            brief_id = str(existing["id"])
        else:
            brief_id = new_id("brief")
            self.db.execute(
                "INSERT INTO daily_briefs(id, brief_date, content_md, data_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (brief_id, brief_date, content_md, json.dumps(data, ensure_ascii=False), utc_now()),
            )
        return self.get_brief(brief_date) or {}

    def get_brief(self, brief_date: str) -> dict[str, Any] | None:
        return self.decode(
            self.db.query_one("SELECT * FROM daily_briefs WHERE brief_date = ?", (brief_date,)), "data"
        )

    def latest_brief(self) -> dict[str, Any] | None:
        return self.decode(
            self.db.query_one("SELECT * FROM daily_briefs ORDER BY brief_date DESC LIMIT 1"), "data"
        )

    def delete_brief(self, brief_date: str) -> None:
        self.db.execute("DELETE FROM daily_briefs WHERE brief_date = ?", (brief_date,))

    def create_email(
        self,
        *,
        application_id: str | None,
        kind: str,
        to_address: str,
        subject: str,
        body: str,
        status: str = "queued",
        provider: str = "local-outbox",
        error: str = "",
    ) -> dict[str, Any]:
        email_id = new_id("email")
        now = utc_now()
        self.db.execute(
            "INSERT INTO email_outbox(id, application_id, kind, to_address, subject, body, status, provider, error, created_at, sent_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                email_id,
                application_id,
                kind,
                to_address,
                subject,
                body,
                status,
                provider,
                error,
                now,
                now if status == "sent" else None,
            ),
        )
        return self.db.query_one("SELECT * FROM email_outbox WHERE id = ?", (email_id,)) or {}

    def create_inbox_email(
        self,
        *,
        from_address: str,
        to_address: str,
        subject: str,
        body_text: str,
        received_at: str,
        source: str = "eml",
        external_id: str = "",
        application_id: str | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        email_id = new_id("inbox")
        self.db.execute(
            "INSERT INTO email_inbox(id, application_id, job_id, from_address, to_address, subject, body_text, received_at, status, source, external_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?, ?)",
            (
                email_id,
                application_id,
                job_id,
                from_address,
                to_address,
                subject,
                body_text,
                received_at,
                source,
                external_id,
                utc_now(),
            ),
        )
        return self.db.query_one("SELECT * FROM email_inbox WHERE id = ?", (email_id,)) or {}

    def list_inbox(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM email_inbox ORDER BY COALESCE(received_at, created_at) DESC LIMIT ?",
            (limit,),
        )

    def get_inbox_email(self, email_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM email_inbox WHERE id = ?", (email_id,))

    def find_inbox_external(self, source: str, external_id: str) -> dict[str, Any] | None:
        if not external_id:
            return None
        return self.db.query_one(
            "SELECT * FROM email_inbox WHERE source = ? AND external_id = ?", (source, external_id)
        )

    def update_inbox_email(self, email_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"status", "application_id", "job_id"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE email_inbox SET {assignments} WHERE id = ?",
                (*values.values(), email_id),
            )
        return self.db.query_one("SELECT * FROM email_inbox WHERE id = ?", (email_id,)) or {}

    def list_emails(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM email_outbox ORDER BY created_at DESC LIMIT ?", (limit,)
        )

    def mark_email(self, email_id: str, status: str, *, provider: str = "", error: str = "") -> dict[str, Any]:
        self.db.execute(
            "UPDATE email_outbox SET status = ?, provider = COALESCE(NULLIF(?, ''), provider), error = ?, sent_at = ? WHERE id = ?",
            (status, provider, error, utc_now() if status == "sent" else None, email_id),
        )
        return self.db.query_one("SELECT * FROM email_outbox WHERE id = ?", (email_id,)) or {}

    def create_run(self, kind: str, scheduled_for: str, catch_up: bool = False) -> str:
        run_id = new_id("jobrun")
        self.db.execute(
            "INSERT INTO job_runs(id, kind, scheduled_for, status, catch_up, created_at) "
            "VALUES (?, ?, ?, 'running', ?, ?)",
            (run_id, kind, scheduled_for, 1 if catch_up else 0, utc_now()),
        )
        return run_id

    def start_run(self, run_id: str) -> None:
        self.db.execute("UPDATE job_runs SET started_at = ? WHERE id = ?", (utc_now(), run_id))

    def finish_run(
        self,
        run_id: str,
        status: str,
        *,
        detail: dict[str, Any] | None = None,
        error: str = "",
        reason: str = "",
    ) -> None:
        self.db.execute(
            "UPDATE job_runs SET finished_at = ?, status = ?, detail_json = ?, error = ?, reason = ? WHERE id = ?",
            (utc_now(), status, json.dumps(detail or {}, ensure_ascii=False), error[:2000], reason, run_id),
        )

    def list_runs(self, limit: int = 50, kind: str = "") -> list[dict[str, Any]]:
        if kind:
            rows = self.db.query(
                "SELECT * FROM job_runs WHERE kind = ? ORDER BY created_at DESC LIMIT ?", (kind, limit)
            )
        else:
            rows = self.db.query("SELECT * FROM job_runs ORDER BY created_at DESC LIMIT ?", (limit,))
        return [self.decode(row, "detail") or {} for row in rows]

    def last_success(self, kind: str) -> dict[str, Any] | None:
        return self.db.query_one(
            "SELECT * FROM job_runs WHERE kind = ? AND status = 'ok' ORDER BY finished_at DESC LIMIT 1",
            (kind,),
        )

    def reconcile_runs(self) -> int:
        rows = self.db.query("SELECT id FROM job_runs WHERE status = 'running'")
        now = utc_now()
        for row in rows:
            self.db.execute(
                "UPDATE job_runs SET status = 'failed', finished_at = ?, error = ?, reason = ? WHERE id = ?",
                (now, "Worker stopped before completion", "reconciled", row["id"]),
            )
        return len(rows)

    # -- lease -----------------------------------------------------------
    def acquire_lease(self, holder: str, ttl_seconds: int = 600) -> bool:
        now = utc_now()
        row = self.db.query_one("SELECT * FROM worker_leases WHERE id = 'worker'")
        if row is not None:
            expiry = parse_time(str(row.get("expires_at") or ""))
            from datetime import UTC, datetime

            if expiry and expiry > datetime.now(UTC) and row.get("holder") != holder:
                return False
        from datetime import UTC, datetime, timedelta

        now = utc_now()
        expires = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).replace(microsecond=0).isoformat()
        if row is None:
            self.db.execute(
                "INSERT INTO worker_leases(id, holder, heartbeat_at, expires_at) VALUES ('worker', ?, ?, ?)",
                (holder, now, expires),
            )
        else:
            self.db.execute(
                "UPDATE worker_leases SET holder = ?, heartbeat_at = ?, expires_at = ? WHERE id = 'worker'",
                (holder, now, expires),
            )
        return True

    def renew_lease(self, holder: str, ttl_seconds: int = 600) -> bool:
        from datetime import UTC, datetime, timedelta

        now = utc_now()
        expires = (datetime.now(UTC) + timedelta(seconds=ttl_seconds)).replace(microsecond=0).isoformat()
        row = self.db.query_one("SELECT holder FROM worker_leases WHERE id = 'worker'")
        if row is None or row.get("holder") != holder:
            return False
        self.db.execute(
            "UPDATE worker_leases SET heartbeat_at = ?, expires_at = ? WHERE id = 'worker' AND holder = ?",
            (now, expires, holder),
        )
        return True

    def release_lease(self, holder: str) -> None:
        self.db.execute("DELETE FROM worker_leases WHERE id = 'worker' AND holder = ?", (holder,))

    def lease_status(self) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM worker_leases WHERE id = 'worker'")

    def counts(self) -> dict[str, int]:
        return {
            "jobs": int(self.db.scalar("SELECT COUNT(*) FROM jobs") or 0),
            "applications": int(self.db.scalar("SELECT COUNT(*) FROM applications") or 0),
            "documents": int(self.db.scalar("SELECT COUNT(*) FROM generated_documents") or 0),
            "interviews": int(self.db.scalar("SELECT COUNT(*) FROM interviews") or 0),
            "pending_approvals": int(
                self.db.scalar("SELECT COUNT(*) FROM approvals WHERE status = 'pending'") or 0
            ),
        }
