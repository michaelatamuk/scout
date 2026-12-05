"""Generated documents, claim ledger, confirmations, and exports."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class DocumentRepo(BaseRepo):
    def create_generated(
        self,
        *,
        job_id: str | None,
        application_id: str | None,
        kind: str,
        title: str,
        content_md: str,
        content_html: str,
        base_cv_id: str | None,
        content_sha256: str,
        diff_sha256: str,
        diff: dict[str, Any],
        model_provider: str = "rules",
        model_name: str = "",
        prompt_version: str = "",
        claims: list[dict[str, Any]] | None = None,
        previous_id: str | None = None,
        version: int = 1,
    ) -> dict[str, Any]:
        doc_id = new_id("doc")
        now = utc_now()
        self.db.execute(
            "INSERT INTO generated_documents(id, job_id, application_id, kind, title, content_md, content_html, "
            "base_cv_id, status, version, previous_id, content_sha256, diff_sha256, model_provider, model_name, "
            "prompt_version, diff_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id,
                job_id,
                application_id,
                kind,
                title,
                content_md,
                content_html,
                base_cv_id,
                version,
                previous_id,
                content_sha256,
                diff_sha256,
                model_provider,
                model_name,
                prompt_version,
                json.dumps(diff, ensure_ascii=False),
                now,
                now,
            ),
        )
        for index, claim in enumerate(claims or []):
            claim_id = new_id("claim")
            self.db.execute(
                "INSERT INTO document_claims(id, document_id, section, text, validation, source_quotes_json, "
                "reasons_json, explanation, sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    claim_id,
                    doc_id,
                    claim.get("section", ""),
                    claim.get("text", ""),
                    claim.get("validation", "needs_review"),
                    json.dumps(claim.get("source_quotes", []), ensure_ascii=False),
                    json.dumps(claim.get("reasons", []), ensure_ascii=False),
                    claim.get("explanation", ""),
                    int(claim.get("sort_order", index)),
                    now,
                ),
            )
            for fact in claim.get("facts", []):
                self.db.execute(
                    "INSERT INTO document_claim_facts(claim_id, fact_id, quote, fact_updated_at) VALUES (?, ?, ?, ?)",
                    (
                        claim_id,
                        fact["id"],
                        fact.get("quote", ""),
                        fact.get("updated_at", ""),
                    ),
                )
        return self.get(doc_id) or {}

    def get(self, doc_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM generated_documents WHERE id = ?", (doc_id,))
        if row is None:
            return None
        doc = self.decode(row, "diff") or {}
        doc["claims"] = self.claims(doc_id)
        doc["exports"] = self.exports(doc_id)
        doc["versions"] = self.versions(doc_id)
        return doc

    def list_generated(
        self, *, job_id: str = "", application_id: str = "", kind: str = "", status: str = ""
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        for key, value in (("job_id", job_id), ("application_id", application_id), ("kind", kind), ("status", status)):
            if value:
                clauses.append(f"{key} = ?")
                params.append(value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT * FROM generated_documents {where} ORDER BY created_at DESC",
            tuple(params),
        )
        items = []
        for row in rows:
            item = dict(row)
            item["claim_count"] = self.db.scalar(
                "SELECT COUNT(*) FROM document_claims WHERE document_id = ?", (item["id"],)
            )
            item["rejected_claims"] = self.db.scalar(
                "SELECT COUNT(*) FROM document_claims WHERE document_id = ? AND validation = 'rejected'",
                (item["id"],),
            )
            items.append(item)
        return items

    def claims(self, doc_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM document_claims WHERE document_id = ? ORDER BY sort_order", (doc_id,)
        )
        claims = []
        for row in rows:
            claim = self.decode(row, "source_quotes") or {}
            facts = self.db.query(
                "SELECT f.id, f.kind, f.title, f.organization, f.detail, f.metric, f.scope, "
                "f.source_quote, f.source_document_id, f.updated_at, cqf.quote, cqf.fact_updated_at "
                "FROM document_claim_facts cqf JOIN facts f ON f.id = cqf.fact_id WHERE cqf.claim_id = ?",
                (claim["id"],),
            )
            claim["facts"] = facts
            confirmation = self.db.query_one(
                "SELECT * FROM document_claim_confirmations WHERE claim_id = ?", (claim["id"],)
            )
            claim["confirmation"] = dict(confirmation) if confirmation else None
            claims.append(claim)
        return claims

    def update_content(self, doc_id: str, content_md: str, content_html: str, content_sha256: str, claims: list[dict[str, Any]]) -> dict[str, Any]:
        doc = self.get(doc_id)
        if doc is None:
            return {}
        if doc.get("frozen_at") or doc.get("status") in {"approved", "exported"}:
            raise ValueError("document is frozen")
        self.db.execute(
            "UPDATE generated_documents SET content_md = ?, content_html = ?, content_sha256 = ?, updated_at = ? "
            "WHERE id = ?",
            (content_md, content_html, content_sha256, utc_now(), doc_id),
        )
        self.db.execute("DELETE FROM document_claims WHERE document_id = ?", (doc_id,))
        # Recreate claims with the same helper logic via a transaction-like sequence.
        now = utc_now()
        for index, claim in enumerate(claims):
            claim_id = new_id("claim")
            self.db.execute(
                "INSERT INTO document_claims(id, document_id, section, text, validation, source_quotes_json, "
                "reasons_json, explanation, sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    claim_id,
                    doc_id,
                    claim.get("section", ""),
                    claim.get("text", ""),
                    claim.get("validation", "needs_review"),
                    json.dumps(claim.get("source_quotes", []), ensure_ascii=False),
                    json.dumps(claim.get("reasons", []), ensure_ascii=False),
                    claim.get("explanation", ""),
                    int(claim.get("sort_order", index)),
                    now,
                ),
            )
            for fact in claim.get("facts", []):
                self.db.execute(
                    "INSERT INTO document_claim_facts(claim_id, fact_id, quote, fact_updated_at) VALUES (?, ?, ?, ?)",
                    (claim_id, fact["id"], fact.get("quote", ""), fact.get("updated_at", "")),
                )
        return self.get(doc_id) or {}

    def set_status(self, doc_id: str, status: str, *, approval_id: str = "") -> None:
        now = utc_now()
        fields = ["status = ?", "updated_at = ?"]
        params: list[Any] = [status, now]
        if status == "approved":
            fields.append("approved_at = ?")
            params.append(now)
        if status == "exported":
            fields.append("exported_at = ?")
            params.append(now)
        if approval_id:
            fields.append("approval_id = ?")
            params.append(approval_id)
        if status in {"approved", "exported"}:
            fields.append("frozen_at = COALESCE(frozen_at, ?)")
            params.append(now)
        params.append(doc_id)
        self.db.execute(f"UPDATE generated_documents SET {', '.join(fields)} WHERE id = ?", tuple(params))

    def freeze(self, doc_id: str) -> None:
        self.db.execute(
            "UPDATE generated_documents SET frozen_at = COALESCE(frozen_at, ?), updated_at = ? WHERE id = ?",
            (utc_now(), utc_now(), doc_id),
        )

    def versions(self, doc_id: str) -> list[dict[str, Any]]:
        doc = self.db.query_one("SELECT id, previous_id FROM generated_documents WHERE id = ?", (doc_id,))
        if doc is None:
            return []
        versions: list[dict[str, Any]] = []
        current = doc_id
        seen: set[str] = set()
        while current and current not in seen:
            seen.add(current)
            row = self.db.query_one(
                "SELECT id, version, status, title, created_at, approved_at, content_sha256 FROM generated_documents WHERE id = ?",
                (current,),
            )
            if row is None:
                break
            versions.append(dict(row))
            parent = self.db.query_one("SELECT previous_id FROM generated_documents WHERE id = ?", (current,))
            current = str(parent["previous_id"]) if parent and parent["previous_id"] else ""
        return versions

    def confirm_claim(self, claim_id: str, actor: str, note: str = "", request_id: str = "") -> dict[str, Any]:
        now = utc_now()
        self.db.execute(
            "INSERT INTO document_claim_confirmations(claim_id, actor, note, confirmed_at, request_id) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(claim_id) DO UPDATE SET actor = excluded.actor, "
            "note = excluded.note, confirmed_at = excluded.confirmed_at, request_id = excluded.request_id",
            (claim_id, actor, note, now, request_id),
        )
        row = self.db.query_one("SELECT * FROM document_claim_confirmations WHERE claim_id = ?", (claim_id,))
        return dict(row) if row else {}

    def add_export(self, document_id: str, fmt: str, file_path: str, sha256: str, approval_id: str = "") -> None:
        self.db.execute(
            "INSERT INTO document_exports(id, document_id, format, file_path, sha256, approval_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (new_id("export"), document_id, fmt, file_path, sha256, approval_id or None, utc_now()),
        )

    def exports(self, doc_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM document_exports WHERE document_id = ? ORDER BY created_at DESC", (doc_id,)
        )
