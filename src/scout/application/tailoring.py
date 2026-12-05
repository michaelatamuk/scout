"""Tailoring use cases: generate, validate, version, and export."""

from __future__ import annotations

from typing import Any

from ..domain.enums import ApplicationState, DocumentKind, DocumentStatus
from ..domain.errors import Conflict, NotFound, Validation
from ..domain.tailoring import compose_cover_letter, compose_cv, unified
from ..domain.tailoring.claims import validate_claim
from . import approvals as approval_service
from .context import Context


def _base_content(ctx: Context, base_cv_id: str | None) -> tuple[str, str | None]:
    bases = ctx.profile.list_cv_bases()
    if base_cv_id:
        base = ctx.profile.get_cv_base(base_cv_id)
        if base is None:
            raise NotFound("CV base")
        return str(base.get("content_md") or ""), str(base.get("id"))
    if bases:
        base = bases[0]
        return str(base.get("content_md") or ""), str(base.get("id"))
    return "", None


def generate(
    ctx: Context,
    job_id: str,
    *,
    kinds: list[str] | None = None,
    base_cv_id: str | None = None,
    tone: str = "direct",
    length: str = "standard",
    use_model: bool = False,
) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    kinds = kinds or [DocumentKind.CV.value, DocumentKind.COVER_LETTER.value]
    profile_data = ctx.profile.get() or {}
    facts = ctx.profile.list_facts()
    requirements = ctx.jobs.list_requirements(job_id)
    base_content, resolved_base = _base_content(ctx, base_cv_id)
    app = job.get("application")
    if not app:
        app = ctx.applications.create(job_id, ApplicationState.TAILORING.value)
        ctx.audit("application.created", "application", str(app["id"]), f"Created for {job.get('title')}")
    app_id = str(app["id"])
    documents = []
    for kind in kinds:
        if kind == DocumentKind.CV.value:
            composed = compose_cv(profile_data, facts, job, requirements, tone=tone, length=length)
        elif kind == DocumentKind.COVER_LETTER.value:
            composed = compose_cover_letter(profile_data, facts, job, requirements, tone=tone, length=length)
        else:
            raise Validation(f"Unsupported document kind: {kind}")
        diff = unified(base_content if kind == DocumentKind.CV.value else "", composed.content_md)
        import hashlib

        content_sha = hashlib.sha256(composed.content_md.encode("utf-8")).hexdigest()
        diff_sha = hashlib.sha256(diff["unified"].encode("utf-8")).hexdigest()
        doc = ctx.documents.create_generated(
            job_id=job_id,
            application_id=app_id,
            kind=kind,
            title=composed.title,
            content_md=composed.content_md,
            content_html=composed.content_html,
            base_cv_id=resolved_base if kind == DocumentKind.CV.value else None,
            content_sha256=content_sha,
            diff_sha256=diff_sha,
            diff=diff,
            model_provider="rules",
            model_name="",
            prompt_version="rules-v1",
            claims=composed.claims,
        )
        doc["warnings"] = composed.warnings
        documents.append(doc)
        ctx.audit(
            "document.generated",
            "document",
            str(doc["id"]),
            f"Generated {kind} for {job.get('title')}",
            {"job_id": job_id, "claims": len(composed.claims)},
        )
    return {"documents": documents, "application_id": app_id}


def get(ctx: Context, doc_id: str) -> dict[str, Any]:
    doc = ctx.documents.get(doc_id)
    if doc is None:
        raise NotFound("Document")
    return doc


def list_documents(
    ctx: Context, *, job_id: str = "", application_id: str = "", kind: str = "", status: str = ""
) -> list[dict[str, Any]]:
    return ctx.documents.list_generated(job_id=job_id, application_id=application_id, kind=kind, status=status)


def update(ctx: Context, doc_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    doc = get(ctx, doc_id)
    if doc.get("frozen_at") or doc.get("status") in {DocumentStatus.APPROVED.value, DocumentStatus.EXPORTED.value}:
        raise Conflict("Approved/exported documents are immutable; regenerate or create a new version.")
    content_md = str(fields.get("content_md", doc.get("content_md") or ""))
    content_html = str(fields.get("content_html", doc.get("content_html") or ""))
    title = str(fields.get("title", doc.get("title") or ""))
    facts_by_id = {str(fact["id"]): fact for fact in ctx.profile.list_facts()}
    allowed_extra = ""
    claims = []
    for index, claim in enumerate(doc.get("claims", [])):
        text = str(claim.get("text") or "")
        fact_ids = [str(fact["id"]) for fact in claim.get("facts", []) if fact.get("id")]
        if text and text not in content_md:
            validation, reasons, explanation = "needs_review", ["text_changed"], "The edited text no longer matches this claim; review it."
        else:
            validation, reasons, explanation = validate_claim(text, fact_ids, facts_by_id, allowed_extra=allowed_extra)
        claims.append(
            {
                "section": claim.get("section"),
                "text": text,
                "facts": claim.get("facts", []),
                "validation": validation,
                "reasons": reasons,
                "explanation": explanation,
                "source_quotes": claim.get("source_quotes", []),
                "sort_order": index,
            }
        )
    import hashlib

    content_sha = hashlib.sha256(content_md.encode("utf-8")).hexdigest()
    updated = ctx.documents.update_content(doc_id, content_md, content_html, content_sha, claims)
    if title != doc.get("title"):
        updated = ctx.documents.get(doc_id) or updated
    ctx.audit("document.edited", "document", doc_id, "Document draft edited")
    return updated


def validate(ctx: Context, doc_id: str) -> dict[str, Any]:
    doc = get(ctx, doc_id)
    facts_by_id = {str(fact["id"]): fact for fact in ctx.profile.list_facts()}
    claims = []
    for _index, claim in enumerate(doc.get("claims", [])):
        fact_ids = [str(fact["id"]) for fact in claim.get("facts", []) if fact.get("id")]
        validation, reasons, explanation = validate_claim(
            str(claim.get("text") or ""), fact_ids, facts_by_id
        )
        claims.append(
            {
                "id": claim.get("id"),
                "validation": validation,
                "reasons": reasons,
                "explanation": explanation,
            }
        )
    return {"document_id": doc_id, "claims": claims}


def diff(ctx: Context, doc_id: str, against: str = "base") -> dict[str, Any]:
    doc = get(ctx, doc_id)
    if against == "base":
        if doc.get("kind") != DocumentKind.CV.value:
            return unified("", str(doc.get("content_md") or ""))
        base_content, _ = _base_content(ctx, str(doc.get("base_cv_id") or "") or None)
        return unified(base_content, str(doc.get("content_md") or ""))
    previous_id = doc.get("previous_id")
    if not previous_id:
        return unified("", str(doc.get("content_md") or ""))
    previous = ctx.documents.get(str(previous_id))
    return unified(str((previous or {}).get("content_md") or ""), str(doc.get("content_md") or ""))


def request_export(
    ctx: Context, doc_id: str, *, formats: list[str] | None = None, note: str = ""
) -> dict[str, Any]:
    return approval_service.request_export_approval(ctx, [doc_id], formats=formats, note=note)


def approve_export(ctx: Context, doc_ids: list[str], *, formats: list[str] | None = None, note: str = "") -> dict[str, Any]:
    return approval_service.approve_and_export(ctx, doc_ids, formats=formats, note=note)


def confirm_claim(ctx: Context, claim_id: str, note: str = "") -> dict[str, Any]:
    claim = ctx.db.query_one("SELECT * FROM document_claims WHERE id = ?", (claim_id,))
    if claim is None:
        raise NotFound("Claim")
    return ctx.documents.confirm_claim(claim_id, ctx.actor, note, request_id="")


def version_count(ctx: Context, doc_id: str) -> int:
    return len(ctx.documents.versions(doc_id))
