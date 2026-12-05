"""Profile, preferences, constraints, documents, CV bases and facts."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo

FACT_FIELDS = (
    "parent_id",
    "kind",
    "title",
    "detail",
    "organization",
    "role",
    "start_date",
    "end_date",
    "location",
    "url",
    "metric",
    "scope",
    "evidence",
    "source_document_id",
    "source_quote",
    "source_offset",
    "verified",
    "tags_json",
    "sort_order",
    "archived",
)


class ProfileRepo(BaseRepo):
    def ensure(self, profile_id: str = "profile_me") -> dict[str, Any]:
        now = utc_now()
        existing = self.db.query_one("SELECT * FROM profile WHERE id = ?", (profile_id,))
        if existing is None:
            self.db.execute(
                "INSERT INTO profile(id, full_name, timezone, created_at, updated_at) "
                "VALUES (?, '', 'Asia/Jerusalem', ?, ?)",
                (profile_id, now, now),
            )
            self.db.execute(
                "INSERT INTO profile_preferences(profile_id, updated_at) VALUES (?, ?)",
                (profile_id, now),
            )
            self.db.execute(
                "INSERT INTO profile_constraints(profile_id, updated_at) VALUES (?, ?)",
                (profile_id, now),
            )
        return self.get(profile_id) or {}

    def mark_onboarding_complete(self, profile_id: str = "profile_me") -> dict[str, Any]:
        now = utc_now()
        self.db.execute(
            "UPDATE profile SET onboarding_completed_at = ?, updated_at = ? WHERE id = ?",
            (now, now, profile_id),
        )
        return self.get(profile_id) or {}

    def get(self, profile_id: str = "profile_me") -> dict[str, Any] | None:
        profile = self.db.query_one("SELECT * FROM profile WHERE id = ?", (profile_id,))
        if profile is None:
            return None
        prefs = self.db.query_one(
            "SELECT * FROM profile_preferences WHERE profile_id = ?", (profile_id,)
        )
        constraints = self.db.query_one(
            "SELECT * FROM profile_constraints WHERE profile_id = ?", (profile_id,)
        )
        decoded_prefs = self.decode(
            prefs,
            "target_roles",
            "seniority",
            "locations",
            "remote_modes",
            "employment_types",
            "languages",
            "industries_avoid",
            "company_sizes",
        ) or {}
        decoded_constraints = self.decode(
            constraints,
            "work_authorization",
            "needs_visa_countries",
        ) or {}
        decoded_prefs.pop("profile_id", None)
        decoded_constraints.pop("profile_id", None)
        return {
            "profile": dict(profile),
            "preferences": decoded_prefs,
            "constraints": decoded_constraints,
        }

    def update_profile(self, fields: dict[str, Any], profile_id: str = "profile_me") -> dict[str, Any]:
        allowed = {
            "full_name",
            "headline",
            "email",
            "phone",
            "location",
            "country",
            "timezone",
            "linkedin_url",
            "github_url",
            "website",
            "summary",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE profile SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), profile_id),
            )
        return self.get(profile_id) or {}

    def update_preferences(self, fields: dict[str, Any], profile_id: str = "profile_me") -> dict[str, Any]:
        allowed = {
            "target_roles",
            "seniority",
            "locations",
            "remote_modes",
            "employment_types",
            "min_salary",
            "salary_currency",
            "languages",
            "industries_avoid",
            "company_sizes",
        }
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            values[f"{key}_json" if isinstance(value, (list, dict)) else key] = (
                json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
            )
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE profile_preferences SET {assignments}, updated_at = ? WHERE profile_id = ?",
                (*values.values(), utc_now(), profile_id),
            )
        return self.get(profile_id) or {}

    def update_constraints(self, fields: dict[str, Any], profile_id: str = "profile_me") -> dict[str, Any]:
        allowed = {
            "work_authorization",
            "needs_visa_countries",
            "relocation",
            "max_commute_minutes",
            "notice_period_days",
            "availability_date",
        }
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            values[f"{key}_json" if isinstance(value, (list, dict)) else key] = (
                json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
            )
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE profile_constraints SET {assignments}, updated_at = ? WHERE profile_id = ?",
                (*values.values(), utc_now(), profile_id),
            )
        return self.get(profile_id) or {}

    # -- documents -------------------------------------------------------
    def create_document(self, **fields: Any) -> dict[str, Any]:
        now = fields.get("created_at") or utc_now()
        doc_id = fields.get("id") or new_id("doc")
        self.db.execute(
            "INSERT INTO documents(id, kind, title, filename, mime_type, size_bytes, sha256, "
            "storage_path, text_content, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id,
                fields.get("kind", "cv"),
                fields.get("title", fields.get("filename", "document")),
                fields.get("filename", ""),
                fields.get("mime_type", "application/octet-stream"),
                int(fields.get("size_bytes", 0)),
                fields.get("sha256", ""),
                fields.get("storage_path", ""),
                fields.get("text_content", ""),
                now,
                now,
            ),
        )
        return self.get_document(doc_id) or {}

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM documents WHERE id = ?", (doc_id,))

    def list_documents(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM documents ORDER BY created_at DESC")

    def delete_document(self, doc_id: str) -> None:
        self.db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    def create_cv_base(self, name: str, content_md: str, document_id: str | None = None, is_default: bool = False) -> dict[str, Any]:
        now = utc_now()
        cv_id = new_id("cv")
        if is_default:
            self.db.execute("UPDATE cv_bases SET is_default = 0")
        self.db.execute(
            "INSERT INTO cv_bases(id, name, document_id, content_md, is_default, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cv_id, name, document_id, content_md, 1 if is_default else 0, now, now),
        )
        return self.get_cv_base(cv_id) or {}

    def get_cv_base(self, cv_id: str) -> dict[str, Any] | None:
        return self.decode(self.db.query_one("SELECT * FROM cv_bases WHERE id = ?", (cv_id,)))

    def list_cv_bases(self) -> list[dict[str, Any]]:
        return [self.decode(row) or {} for row in self.db.query("SELECT * FROM cv_bases ORDER BY is_default DESC, created_at DESC")]

    def update_cv_base(self, cv_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"name", "content_md", "is_default", "document_id"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values.get("is_default"):
            self.db.execute("UPDATE cv_bases SET is_default = 0")
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE cv_bases SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), cv_id),
            )
        return self.get_cv_base(cv_id) or {}

    # -- facts -----------------------------------------------------------
    def create_fact(self, fields: dict[str, Any], profile_id: str = "profile_me") -> dict[str, Any]:
        now = utc_now()
        fact_id = fields.get("id") or new_id("fact")
        nullable = {"parent_id", "source_document_id", "source_offset"}
        values = {
            key: (fields.get(key) or None if key in nullable else fields.get(key, ""))
            for key in FACT_FIELDS
        }
        values["verified"] = 1 if fields.get("verified") else 0
        values["archived"] = 1 if fields.get("archived") else 0
        values["sort_order"] = int(fields.get("sort_order", 0) or 0)
        values["tags_json"] = json.dumps(fields.get("tags", []), ensure_ascii=False)
        columns = ["id", "profile_id", *FACT_FIELDS, "created_at", "updated_at"]
        params = (
            fact_id,
            profile_id,
            *(values[key] for key in FACT_FIELDS),
            now,
            now,
        )
        placeholders = ", ".join("?" for _ in columns)
        self.db.execute(
            f"INSERT INTO facts({', '.join(columns)}) VALUES ({placeholders})",
            params,
        )
        return self.get_fact(fact_id) or {}

    def get_fact(self, fact_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM facts WHERE id = ?", (fact_id,))
        return self.decode(row, "tags")

    def list_facts(self, include_archived: bool = False, profile_id: str = "profile_me") -> list[dict[str, Any]]:
        clause = "" if include_archived else " AND archived = 0"
        rows = self.db.query(
            f"SELECT * FROM facts WHERE profile_id = ?{clause} ORDER BY sort_order, created_at",
            (profile_id,),
        )
        return [self.decode(row, "tags") or {} for row in rows]

    def update_fact(self, fact_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = set(FACT_FIELDS)
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key == "tags":
                values["tags_json"] = json.dumps(value, ensure_ascii=False)
            elif key in {"verified", "archived"}:
                values[key] = 1 if value else 0
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE facts SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), fact_id),
            )
        return self.get_fact(fact_id) or {}

    def archive_fact(self, fact_id: str) -> None:
        self.db.execute("UPDATE facts SET archived = 1, updated_at = ? WHERE id = ?", (utc_now(), fact_id))

    def merge_facts(self, source_ids: list[str], target_id: str) -> None:
        now = utc_now()
        for source_id in source_ids:
            if source_id == target_id:
                continue
            self.db.execute("UPDATE facts SET archived = 1, updated_at = ? WHERE id = ?", (now, source_id))
            self.db.execute(
                "UPDATE document_claim_facts SET fact_id = ? WHERE fact_id = ?",
                (target_id, source_id),
            )

    def fact_count(self, profile_id: str = "profile_me") -> int:
        return int(
            self.db.scalar(
                "SELECT COUNT(*) FROM facts WHERE profile_id = ? AND archived = 0",
                (profile_id,),
            )
            or 0
        )
