"""Applications, events, documents sent, contacts, and follow-ups."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class ApplicationRepo(BaseRepo):
    def create(
        self,
        job_id: str,
        state: str = "discovered",
        *,
        channel: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        app_id = new_id("app")
        now = utc_now()
        self.db.execute(
            "INSERT INTO applications(id, job_id, state, channel, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (app_id, job_id, state, channel, notes, now, now),
        )
        self.add_event(app_id, "", state, "application.created", "Application created", "web-user")
        return self.get(app_id) or {}

    def get(self, app_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM applications WHERE id = ?", (app_id,))
        if row is None:
            return None
        app = dict(row)
        app["job"] = self.db.query_one("SELECT * FROM jobs WHERE id = ?", (app["job_id"],))
        app["events"] = self.events(app_id)
        app["documents"] = self.documents(app_id)
        app["contacts"] = self.contacts(app_id)
        app["followups"] = self.followups(app_id)
        app["interviews"] = self.db.query(
            "SELECT * FROM interviews WHERE application_id = ? ORDER BY scheduled_at", (app_id,)
        )
        return app

    def get_by_job(self, job_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT id FROM applications WHERE job_id = ?", (job_id,))
        return self.get(str(row["id"])) if row else None

    def list_applications(self, state: str = "", q: str = "") -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if state:
            clauses.append("a.state = ?")
            params.append(state)
        if q:
            clauses.append("(j.title LIKE ? OR j.company LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT a.*, j.title AS job_title, j.company AS job_company, j.location AS job_location, "
            f"j.url AS job_url FROM applications a JOIN jobs j ON j.id = a.job_id {where} "
            f"ORDER BY a.updated_at DESC",
            tuple(params),
        )
        items = []
        for row in rows:
            item = dict(row)
            item["documents_count"] = self.db.scalar(
                "SELECT COUNT(*) FROM application_documents WHERE application_id = ?", (item["id"],)
            )
            item["followups_due"] = self.db.scalar(
                "SELECT COUNT(*) FROM follow_ups WHERE application_id = ? AND status = 'pending'",
                (item["id"],),
            )
            items.append(item)
        return items

    def update(self, app_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "state",
            "channel",
            "salary_expectation",
            "confirmation_ref",
            "next_action",
            "next_action_at",
            "deadline_at",
            "notes",
            "closed_reason",
            "applied_at",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE applications SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), app_id),
            )
        return self.get(app_id) or {}

    def transition(
        self,
        app_id: str,
        from_state: str,
        to_state: str,
        *,
        actor: str,
        note: str = "",
        action: str = "application.transitioned",
        meta: dict[str, Any] | None = None,
        fields: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        updates = {"state": to_state, **(fields or {})}
        if to_state == "applied" and "applied_at" not in updates:
            updates["applied_at"] = now
        assignments = ", ".join(f"{key} = ?" for key in updates)
        self.db.execute(
            f"UPDATE applications SET {assignments}, updated_at = ? WHERE id = ? AND state = ?",
            (*updates.values(), now, app_id, from_state),
        )
        self.add_event(app_id, from_state, to_state, action, note, actor, meta or {})
        return self.get(app_id) or {}

    def add_event(
        self,
        app_id: str,
        from_state: str,
        to_state: str,
        action: str,
        note: str,
        actor: str,
        meta: dict[str, Any] | None = None,
    ) -> str:
        event_id = new_id("evt")
        self.db.execute(
            "INSERT INTO application_events(id, application_id, from_state, to_state, action, note, actor, meta_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_id,
                app_id,
                from_state,
                to_state,
                action,
                note,
                actor,
                json.dumps(meta or {}, ensure_ascii=False),
                utc_now(),
            ),
        )
        return event_id

    def events(self, app_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM application_events WHERE application_id = ? ORDER BY created_at, id",
            (app_id,),
        )
        return [self.decode(row, "meta") or {} for row in rows]

    def add_document(
        self,
        app_id: str,
        document_id: str,
        *,
        role: str,
        version: int,
        channel: str,
        file_path: str = "",
        sha256: str = "",
        approval_id: str = "",
    ) -> dict[str, Any]:
        row_id = new_id("appdoc")
        self.db.execute(
            "INSERT INTO application_documents(id, application_id, document_id, role, version, sent_at, channel, "
            "file_path, sha256, approval_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row_id,
                app_id,
                document_id,
                role,
                version,
                utc_now(),
                channel,
                file_path,
                sha256,
                approval_id or None,
                utc_now(),
            ),
        )
        self.add_event(app_id, "", "", "document.attached", f"Attached {role} v{version}", "web-user", {"document_id": document_id})
        return self.db.query_one("SELECT * FROM application_documents WHERE id = ?", (row_id,)) or {}

    def documents(self, app_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT ad.*, gd.title, gd.kind, gd.status FROM application_documents ad "
            "JOIN generated_documents gd ON gd.id = ad.document_id WHERE ad.application_id = ? "
            "ORDER BY ad.sent_at DESC",
            (app_id,),
        )

    def add_contact(self, app_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        contact_id = new_id("contact")
        self.db.execute(
            "INSERT INTO application_contacts(id, application_id, name, role, email, phone, url, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                contact_id,
                app_id,
                fields.get("name", ""),
                fields.get("role", ""),
                fields.get("email", ""),
                fields.get("phone", ""),
                fields.get("url", ""),
                fields.get("notes", ""),
                utc_now(),
            ),
        )
        self.add_event(app_id, "", "", "contact.added", f"Added contact {fields.get('name', '')}", "web-user")
        return self.db.query_one("SELECT * FROM application_contacts WHERE id = ?", (contact_id,)) or {}

    def contacts(self, app_id: str) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM application_contacts WHERE application_id = ? ORDER BY created_at", (app_id,))

    def update_contact(self, contact_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"name", "role", "email", "phone", "url", "notes"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(f"UPDATE application_contacts SET {assignments} WHERE id = ?", (*values.values(), contact_id))
        return self.db.query_one("SELECT * FROM application_contacts WHERE id = ?", (contact_id,)) or {}

    def delete_contact(self, contact_id: str) -> None:
        self.db.execute("DELETE FROM application_contacts WHERE id = ?", (contact_id,))

    def add_followup(self, app_id: str, due_at: str, kind: str = "follow_up", note: str = "") -> dict[str, Any]:
        followup_id = new_id("fu")
        self.db.execute(
            "INSERT INTO follow_ups(id, application_id, due_at, kind, status, note, created_at) "
            "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
            (followup_id, app_id, due_at, kind, note, utc_now()),
        )
        self.add_event(app_id, "", "", "followup.scheduled", f"{kind} due {due_at}", "web-user")
        return self.db.query_one("SELECT * FROM follow_ups WHERE id = ?", (followup_id,)) or {}

    def followups(self, app_id: str) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM follow_ups WHERE application_id = ? ORDER BY due_at", (app_id,))

    def update_followup(self, followup_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"due_at", "kind", "status", "note", "approval_id"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values.get("status") in {"done", "dismissed"}:
            values["completed_at"] = utc_now()
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(f"UPDATE follow_ups SET {assignments} WHERE id = ?", (*values.values(), followup_id))
        return self.db.query_one("SELECT * FROM follow_ups WHERE id = ?", (followup_id,)) or {}

    def due_followups(self, now: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT f.*, a.job_id, j.title AS job_title, j.company AS job_company FROM follow_ups f "
            "JOIN applications a ON a.id = f.application_id JOIN jobs j ON j.id = a.job_id "
            "WHERE f.status = 'pending' AND f.due_at <= ? ORDER BY f.due_at LIMIT ?",
            (now, limit),
        )

    def counts(self) -> dict[str, int]:
        return {
            "applications": int(self.db.scalar("SELECT COUNT(*) FROM applications") or 0),
            "interviews": int(self.db.scalar("SELECT COUNT(*) FROM interviews") or 0),
        }

