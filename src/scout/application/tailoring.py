"""Tailoring use cases: generate, validate, version, and export."""

from __future__ import annotations

from typing import Any

from ..adapters.llm.client import ChatClient
from ..domain.enums import ApplicationState, DocumentKind, DocumentStatus
from ..domain.errors import Conflict, NotFound, Validation
from ..domain.tailoring import Composed, compose_cover_letter, compose_cv, md_to_html, unified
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
    force: bool = False,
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
        if kind in {DocumentKind.CV.value, DocumentKind.COVER_LETTER.value} and use_model and not force:
            reusable = next(
                (
                    item
                    for item in ctx.documents.list_generated(job_id=job_id, kind=kind)
                    if item.get("status") in {"draft", "validated"}
                    and int(item.get("rejected_claims") or 0) == 0
                    and item.get("model_provider") != "rules"
                ),
                None,
            )
            if reusable is not None:
                reusable_doc = ctx.documents.get(str(reusable["id"]))
                if reusable_doc:
                    documents.append(reusable_doc)
                    continue
        if kind == DocumentKind.CV.value:
            composed = compose_cv(profile_data, facts, job, requirements, tone=tone, length=length)
            if use_model:
                composed = _model_cv(ctx, job, requirements, facts, composed)
        elif kind == DocumentKind.COVER_LETTER.value:
            composed = compose_cover_letter(profile_data, facts, job, requirements, tone=tone, length=length)
            if use_model:
                composed = _model_cover_letter(ctx, job, requirements, facts, composed)
        else:
            raise Validation(f"Unsupported document kind: {kind}")
        diff = unified(base_content if kind == DocumentKind.CV.value else "", composed.content_md)
        import hashlib

        used_model = use_model and any(
            "written by the model" in str(warning).lower() for warning in composed.warnings
        )
        content_sha = hashlib.sha256(composed.content_md.encode("utf-8")).hexdigest()
        diff_sha = hashlib.sha256(diff["unified"].encode("utf-8")).hexdigest()
        existing = next(
            (
                item
                for item in ctx.documents.list_generated(job_id=job_id, kind=kind)
                if item.get("content_sha256") == content_sha
                and item.get("status") in {"draft", "validated", "needs_review"}
            ),
            None,
        )
        if existing is not None:
            existing_doc = ctx.documents.get(str(existing["id"]))
            if existing_doc:
                documents.append(existing_doc)
                continue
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
            model_provider="DeepSeek" if used_model else "rules",
            model_name=ctx.settings.ai_model if used_model else "",
            prompt_version="model-v1" if used_model else "rules-v1",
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


def _model_cv(
    ctx: Context,
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    fallback: Composed,
) -> Composed:
    key = ctx.secret_value("llm_api_key")
    if not key:
        return fallback
    selected = [
        fact
        for fact in facts
        if fact.get("kind") in {"experience", "achievement", "skill", "education", "project", "language", "certification"}
    ][:18]
    if not selected:
        return fallback
    profile = (ctx.profile.get() or {}).get("profile", {})
    fact_lines = "\n".join(
        f"- {fact.get('kind')}: {fact.get('title')} | {fact.get('detail') or ''} | "
        f"{fact.get('organization') or ''} | {fact.get('metric') or ''} | "
        f"{fact.get('start_date') or ''}-{fact.get('end_date') or ''}"
        for fact in selected
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You write a concise one-page CV in Markdown. Use only the FACTS. "
                "Never invent employers, titles, dates, numbers, metrics, skills, education, languages or "
                "certifications. Do not add a skill or employer that is not in the FACTS. "
                "Use the sections: # Name, ## Summary, ## Experience, ## Skills, ## Education. "
                "Return the CV only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Name: {profile.get('full_name') or ''}\n"
                f"Headline: {profile.get('headline') or ''}\n"
                f"Location: {profile.get('location') or ''}\n"
                f"Target role: {job.get('title') or ''} at {job.get('company') or ''}\n\n"
                f"FACTS:\n{fact_lines}\n\n"
                "Write a one-page CV. Keep bullets concrete and evidence-based."
            ),
        },
    ]
    try:
        client = ChatClient(ctx.settings.ai_base_url, key, ctx.settings.ai_model)
        text = client.complete(messages, temperature=0.2, max_tokens=1600)
    except Exception:
        return fallback
    facts_by_id = {str(fact["id"]): fact for fact in selected}
    validation, reasons, explanation = validate_claim(
        text,
        list(facts_by_id),
        facts_by_id,
        allowed_extra=" ".join(
            [
                str(profile.get("full_name") or ""),
                str(profile.get("headline") or ""),
                str(profile.get("location") or ""),
                str(job.get("company") or ""),
                str(job.get("title") or ""),
                str(job.get("location") or ""),
            ]
        ),
    )
    if validation != "grounded":
        return fallback
    claim = {
        "section": "cv.model",
        "text": text,
        "facts": [
            {
                "id": str(fact["id"]),
                "kind": fact.get("kind"),
                "title": fact.get("title"),
                "detail": fact.get("detail"),
                "organization": fact.get("organization"),
                "source_quote": fact.get("source_quote"),
                "updated_at": fact.get("updated_at"),
            }
            for fact in selected
        ],
        "validation": validation,
        "reasons": reasons,
        "explanation": explanation,
        "source_quotes": [str(fact.get("source_quote") or "") for fact in selected if fact.get("source_quote")],
        "sort_order": 0,
    }
    return Composed(
        title=fallback.title,
        content_md=text,
        content_html=md_to_html(text),
        claims=[claim],
        warnings=["CV written by the model and validated against linked facts."],
    )


def _model_cover_letter(
    ctx: Context,
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    fallback: Composed,
) -> Composed:
    """Rewrite a cover letter with the model, but only keep it if claims validate.

    The deterministic letter is the fallback. The model is never allowed to make
    up numbers, employers or skills; a rejected claim returns the fallback.
    """
    key = ctx.secret_value("llm_api_key")
    if not key:
        return fallback
    selected = [
        fact
        for fact in facts
        if fact.get("kind") in {"experience", "achievement", "skill", "education", "language"}
    ][:10]
    if not selected:
        return fallback
    fact_lines = "\n".join(
        f"- {fact.get('kind')}: {fact.get('title')} | {fact.get('detail') or ''} | "
        f"{fact.get('organization') or ''} | {fact.get('metric') or ''}"
        for fact in selected
    )
    skills = ", ".join(str(item.get("skill") or "") for item in requirements if item.get("skill"))
    messages = [
        {
            "role": "system",
            "content": (
                "You write a concise, honest cover letter for one job. Use only the FACTS. "
                "Never invent employers, titles, dates, numbers, metrics, skills or education. "
                "Do not mention requisition numbers. Do not claim a requirement the facts do not support. "
                "Return only the letter body, no headings, no commentary."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Company: {job.get('company') or ''}\n"
                f"Role: {job.get('title') or ''}\n"
                f"Location: {job.get('location') or ''}\n"
                f"Relevant requirements: {skills}\n\n"
                f"FACTS:\n{fact_lines}\n\n"
                "Write 150-220 words. Direct tone. Mention only supported skills and achievements."
            ),
        },
    ]
    try:
        client = ChatClient(ctx.settings.ai_base_url, key, ctx.settings.ai_model)
        text = client.complete(messages, temperature=0.3, max_tokens=1400)
    except Exception:
        return fallback
    facts_by_id = {str(fact["id"]): fact for fact in selected}
    validation, reasons, explanation = validate_claim(
        text,
        list(facts_by_id),
        facts_by_id,
        allowed_extra=" ".join(
            [
                str(job.get("company") or ""),
                str(job.get("title") or ""),
                str(job.get("location") or ""),
                str(job.get("description_text") or ""),
            ]
            + [str(item.get("quote") or item.get("text") or "") for item in requirements]
        ),
        allow_extra_numbers=False,
    )
    if validation != "grounded":
        return fallback
    claim = {
        "section": "cover.model",
        "text": text,
        "facts": [
            {
                "id": str(fact["id"]),
                "kind": fact.get("kind"),
                "title": fact.get("title"),
                "detail": fact.get("detail"),
                "organization": fact.get("organization"),
                "source_quote": fact.get("source_quote"),
                "updated_at": fact.get("updated_at"),
            }
            for fact in selected
        ],
        "validation": validation,
        "reasons": reasons,
        "explanation": explanation,
        "source_quotes": [str(fact.get("source_quote") or "") for fact in selected if fact.get("source_quote")],
        "sort_order": 0,
    }
    return Composed(
        title=fallback.title,
        content_md=text,
        content_html=md_to_html(text),
        claims=[claim],
        warnings=["Cover letter written by the model and validated against linked facts."],
    )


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
