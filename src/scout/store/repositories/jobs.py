"""Sources, source runs, jobs, origins, requirements, and user state."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ...domain.text import canonical_job_key, fingerprint
from .base import BaseRepo


class JobRepo(BaseRepo):
    # -- sources ---------------------------------------------------------
    def list_sources(self) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM job_sources ORDER BY pack, name")
        return [self._source(row) or {} for row in rows]

    def get_source(self, source_id: str) -> dict[str, Any] | None:
        return self._source(self.db.query_one("SELECT * FROM job_sources WHERE id = ?", (source_id,)))

    def get_source_by_slug(self, slug: str) -> dict[str, Any] | None:
        return self._source(self.db.query_one("SELECT * FROM job_sources WHERE slug = ?", (slug,)))

    @staticmethod
    def _source(row: dict[str, Any] | None) -> dict[str, Any] | None:
        if row is None:
            return None
        result = dict(row)
        for key in ("country_codes", "config"):
            raw = result.pop(f"{key}_json", "[]" if key == "country_codes" else "{}")
            try:
                result[key] = json.loads(raw)
            except (TypeError, ValueError):
                result[key] = [] if key == "country_codes" else {}
        result["enabled"] = bool(result.get("enabled"))
        result["user_modified"] = bool(result.get("user_modified"))
        return result

    def create_source(self, fields: dict[str, Any], *, user_modified: bool = False) -> dict[str, Any]:
        now = utc_now()
        source_id = fields.get("id") or new_id("src")
        self.db.execute(
            "INSERT INTO job_sources(id, slug, name, adapter, pack, country_codes_json, mode, compliance, "
            "enabled, base_url, config_json, credential_ref, rate_limit_per_minute, notes, health, "
            "user_modified, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                source_id,
                fields["slug"],
                fields.get("name", fields["slug"]),
                fields["adapter"],
                fields.get("pack", "global"),
                json.dumps(fields.get("country_codes", []), ensure_ascii=False),
                fields.get("mode", "assisted"),
                fields.get("compliance", "assisted"),
                1 if fields.get("enabled") else 0,
                fields.get("base_url", ""),
                json.dumps(fields.get("config", {}), ensure_ascii=False),
                fields.get("credential_ref", ""),
                int(fields.get("rate_limit_per_minute", 30)),
                fields.get("notes", ""),
                fields.get("health", "ok"),
                1 if user_modified else 0,
                now,
                now,
            ),
        )
        return self.get_source(source_id) or {}

    def update_source(self, source_id: str, fields: dict[str, Any], *, user_modified: bool = True) -> dict[str, Any]:
        allowed = {
            "name",
            "adapter",
            "pack",
            "country_codes",
            "mode",
            "compliance",
            "enabled",
            "base_url",
            "config",
            "credential_ref",
            "rate_limit_per_minute",
            "notes",
            "health",
            "consecutive_failures",
            "last_run_at",
            "last_success_at",
        }
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key == "country_codes":
                values["country_codes_json"] = json.dumps(value, ensure_ascii=False)
            elif key == "config":
                values["config_json"] = json.dumps(value, ensure_ascii=False)
            elif key == "enabled":
                values["enabled"] = 1 if value else 0
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE job_sources SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), source_id),
            )
        if user_modified:
            self.db.execute("UPDATE job_sources SET user_modified = 1 WHERE id = ?", (source_id,))
        return self.get_source(source_id) or {}

    def delete_source(self, source_id: str) -> None:
        # Origins cascade; jobs remain and are marked stale if they have no origin.
        self.db.execute("DELETE FROM job_sources WHERE id = ?", (source_id,))
        self.db.execute(
            "UPDATE jobs SET status = 'stale', updated_at = ? WHERE id NOT IN "
            "(SELECT DISTINCT job_id FROM job_origins) AND status = 'open'",
            (utc_now(),),
        )

    def create_source_run(self, source_id: str, trigger: str, catch_up: bool = False) -> str:
        run_id = new_id("run")
        self.db.execute(
            "INSERT INTO job_source_runs(id, source_id, trigger, started_at, status, catch_up) "
            "VALUES (?, ?, ?, ?, 'running', ?)",
            (run_id, source_id, trigger, utc_now(), 1 if catch_up else 0),
        )
        return run_id

    def finish_source_run(
        self,
        run_id: str,
        status: str,
        *,
        fetched: int = 0,
        normalized: int = 0,
        inserted: int = 0,
        updated: int = 0,
        duplicates: int = 0,
        errors: list[str] | None = None,
        reason: str = "",
    ) -> None:
        self.db.execute(
            "UPDATE job_source_runs SET finished_at = ?, status = ?, fetched = ?, normalized = ?, "
            "inserted = ?, updated = ?, duplicates = ?, errors_json = ?, reason = ? WHERE id = ?",
            (
                utc_now(),
                status,
                fetched,
                normalized,
                inserted,
                updated,
                duplicates,
                json.dumps(errors or [], ensure_ascii=False),
                reason,
                run_id,
            ),
        )

    def list_source_runs(self, source_id: str, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM job_source_runs WHERE source_id = ? ORDER BY started_at DESC LIMIT ?",
            (source_id, limit),
        )
        return [self.decode(row, "errors") or {} for row in rows]

    # -- jobs ------------------------------------------------------------
    def _job_id_for_key(self, key: str) -> str | None:
        alias = self.db.query_one("SELECT canonical_job_id FROM job_aliases WHERE alias_key = ?", (key,))
        if alias:
            return str(alias["canonical_job_id"])
        row = self.db.query_one("SELECT id FROM jobs WHERE canonical_key = ?", (key,))
        return str(row["id"]) if row else None

    def upsert_job(self, job: dict[str, Any], source: dict[str, Any], raw: dict[str, Any] | None = None) -> tuple[str, bool, bool]:
        """Returns (job_id, inserted, duplicate)."""

        now = utc_now()
        title = job.get("title") or "Untitled role"
        company = job.get("company") or source.get("name") or "Unknown company"
        location = job.get("location") or ""
        key = job.get("canonical_key") or canonical_job_key(title, company, location)
        existing_id = self._job_id_for_key(key)
        external_id = str(job.get("external_id") or job.get("url") or "")[:500]
        if existing_id:
            self.db.execute(
                "UPDATE jobs SET last_seen_at = ?, status = 'open', updated_at = ?, "
                "apply_url = CASE WHEN ? != '' THEN ? ELSE apply_url END, "
                "description_text = CASE WHEN ? != '' THEN ? ELSE description_text END "
                "WHERE id = ?",
                (
                    now,
                    now,
                    job.get("apply_url") or "",
                    job.get("apply_url") or "",
                    job.get("description_text") or "",
                    job.get("description_text") or "",
                    existing_id,
                ),
            )
            self._add_origin(existing_id, source["id"], external_id, job.get("url") or "", raw or {})
            return existing_id, False, True

        job_id = job.get("id") or new_id("job")
        self.db.execute(
            "INSERT INTO jobs(id, canonical_key, title, company, company_slug, location, city, country, "
            "remote_mode, employment_type, seniority, description_md, description_text, language, salary_min, "
            "salary_max, salary_currency, salary_period, visa_sponsorship, url, apply_url, posted_at, expires_at, "
            "first_seen_at, last_seen_at, status, fingerprint, raw_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                job_id,
                key,
                title,
                company,
                job.get("company_slug", ""),
                location,
                job.get("city", ""),
                job.get("country", source.get("country_codes", [""])[0] if source.get("country_codes") else ""),
                job.get("remote_mode", "unknown"),
                job.get("employment_type", "unknown"),
                job.get("seniority", "unknown"),
                job.get("description_md", job.get("description_text", "")),
                job.get("description_text", ""),
                job.get("language", ""),
                job.get("salary_min"),
                job.get("salary_max"),
                job.get("salary_currency", ""),
                job.get("salary_period", ""),
                job.get("visa_sponsorship", "unknown"),
                job.get("url") or "",
                job.get("apply_url") or "",
                job.get("posted_at"),
                job.get("expires_at"),
                now,
                now,
                "open",
                job.get("fingerprint") or fingerprint(title, company, job.get("city", "")),
                json.dumps(raw or {}, ensure_ascii=False)[:200_000],
                now,
                now,
            ),
        )
        self._add_origin(job_id, source["id"], external_id, job.get("url") or "", raw or {})
        return job_id, True, False

    def _add_origin(self, job_id: str, source_id: str, external_id: str, url: str, raw: dict[str, Any]) -> None:
        now = utc_now()
        self.db.execute(
            "INSERT INTO job_origins(id, job_id, source_id, external_id, url, raw_json, first_seen_at, last_seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(source_id, external_id) DO UPDATE SET last_seen_at = excluded.last_seen_at, url = excluded.url",
            (
                new_id("origin"),
                job_id,
                source_id,
                external_id,
                url,
                json.dumps(raw, ensure_ascii=False)[:100_000],
                now,
                now,
            ),
        )

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if row is None:
            return None
        job = dict(row)
        job["origins"] = self.db.query(
            "SELECT o.*, s.name AS source_name, s.mode AS source_mode, s.slug AS source_slug "
            "FROM job_origins o JOIN job_sources s ON s.id = o.source_id WHERE o.job_id = ? ORDER BY o.last_seen_at DESC",
            (job_id,),
        )
        job["requirements"] = self.list_requirements(job_id)
        state = self.db.query_one("SELECT * FROM job_user_state WHERE job_id = ?", (job_id,))
        job["user_state"] = dict(state) if state else {"job_id": job_id, "inbox_state": "new", "feedback": "", "feedback_reason": "", "notes": ""}
        app = self.db.query_one("SELECT * FROM applications WHERE job_id = ?", (job_id,))
        job["application"] = dict(app) if app else None
        return job

    def list_jobs(
        self,
        *,
        q: str = "",
        inbox_state: str = "",
        country: str = "",
        remote: str = "",
        source_id: str = "",
        include_stale: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        clauses: list[str] = []
        params: list[Any] = []
        if not include_stale:
            clauses.append("j.status != 'stale'")
        if q:
            clauses.append("(j.title LIKE ? OR j.company LIKE ? OR j.description_text LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like, like])
        if country:
            clauses.append("j.country = ?")
            params.append(country)
        if remote:
            clauses.append("j.remote_mode = ?")
            params.append(remote)
        if inbox_state:
            clauses.append("COALESCE(s.inbox_state, 'new') = ?")
            params.append(inbox_state)
        if source_id:
            clauses.append("EXISTS (SELECT 1 FROM job_origins o WHERE o.job_id = j.id AND o.source_id = ?)")
            params.append(source_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT j.*, s.inbox_state AS inbox_state, s.feedback AS feedback "
            f"FROM jobs j LEFT JOIN job_user_state s ON s.job_id = j.id {where} "
            f"ORDER BY COALESCE(j.posted_at, j.first_seen_at) DESC, j.id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        total = int(
            self.db.scalar(
                f"SELECT COUNT(*) FROM jobs j LEFT JOIN job_user_state s ON s.job_id = j.id {where}",
                tuple(params),
            )
            or 0
        )
        items = []
        for row in rows:
            job = dict(row)
            job["inbox_state"] = job.get("inbox_state") or "new"
            items.append(job)
        return items, total

    def update_job(self, job_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "title",
            "company",
            "location",
            "city",
            "country",
            "remote_mode",
            "employment_type",
            "seniority",
            "description_md",
            "description_text",
            "language",
            "salary_min",
            "salary_max",
            "salary_currency",
            "salary_period",
            "visa_sponsorship",
            "url",
            "apply_url",
            "posted_at",
            "expires_at",
            "status",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE jobs SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), job_id),
            )
        return self.get_job(job_id) or {}

    def merge_job(self, source_job_id: str, target_job_id: str) -> None:
        now = utc_now()
        source = self.db.query_one("SELECT canonical_key FROM jobs WHERE id = ?", (source_job_id,))
        if source:
            self.db.execute(
                "INSERT INTO job_aliases(alias_key, canonical_job_id, created_at) VALUES (?, ?, ?) "
                "ON CONFLICT(alias_key) DO UPDATE SET canonical_job_id = excluded.canonical_job_id",
                (source["canonical_key"], target_job_id, now),
            )
        self.db.execute(
            "UPDATE job_origins SET job_id = ? WHERE job_id = ?", (target_job_id, source_job_id)
        )
        self.db.execute(
            "UPDATE jobs SET merged_into = ?, status = 'closed', updated_at = ? WHERE id = ?",
            (target_job_id, now, source_job_id),
        )

    def set_user_state(self, job_id: str, **fields: Any) -> dict[str, Any]:
        now = utc_now()
        existing = self.db.query_one("SELECT job_id FROM job_user_state WHERE job_id = ?", (job_id,))
        if existing is None:
            self.db.execute(
                "INSERT INTO job_user_state(job_id, inbox_state, feedback, feedback_reason, notes, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    job_id,
                    fields.get("inbox_state", "new"),
                    fields.get("feedback", ""),
                    fields.get("feedback_reason", ""),
                    fields.get("notes", ""),
                    now,
                ),
            )
        else:
            allowed = {"inbox_state", "feedback", "feedback_reason", "notes"}
            values = {key: value for key, value in fields.items() if key in allowed}
            if values:
                assignments = ", ".join(f"{key} = ?" for key in values)
                self.db.execute(
                    f"UPDATE job_user_state SET {assignments}, updated_at = ? WHERE job_id = ?",
                    (*values.values(), now, job_id),
                )
        row = self.db.query_one("SELECT * FROM job_user_state WHERE job_id = ?", (job_id,))
        return dict(row) if row else {}

    def replace_requirements(self, job_id: str, requirements: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM job_requirements WHERE job_id = ?", (job_id,))
        now = utc_now()
        for item in requirements:
            self.db.execute(
                "INSERT INTO job_requirements(id, job_id, kind, text, skill, quote, section, offset, weight, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    item.get("id") or new_id("req"),
                    job_id,
                    item.get("kind", "responsibility"),
                    item.get("text", ""),
                    item.get("skill", ""),
                    item.get("quote", item.get("text", "")),
                    item.get("section", ""),
                    int(item.get("offset", 0)),
                    float(item.get("weight", 1)),
                    now,
                ),
            )

    def list_requirements(self, job_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM job_requirements WHERE job_id = ? ORDER BY kind, offset", (job_id,)
        )

    def mark_stale(self, days: int = 21) -> int:
        rows = self.db.query(
            "SELECT id FROM jobs WHERE status = 'open' AND last_seen_at < datetime('now', ?)",
            (f"-{int(days)} days",),
        )
        # datetime() is SQLite-only; fall back to a Python cutoff for portability.
        if self.db.dialect != "sqlite":
            from datetime import UTC, datetime, timedelta

            cutoff = (datetime.now(UTC) - timedelta(days=days)).replace(microsecond=0).isoformat()
            rows = self.db.query(
                "SELECT id FROM jobs WHERE status = 'open' AND last_seen_at < ?", (cutoff,)
            )
        for row in rows:
            self.db.execute("UPDATE jobs SET status = 'stale', updated_at = ? WHERE id = ?", (utc_now(), row["id"]))
        return len(rows)

    def job_count(self) -> int:
        return int(self.db.scalar("SELECT COUNT(*) FROM jobs") or 0)
