"""Application lifecycle, documents, contacts, and follow-ups."""

from __future__ import annotations

from typing import Any

from ..domain.applications import require_transition
from ..domain.clock import utc_now
from ..domain.enums import ApplicationState
from ..domain.errors import ApprovalRequired, Conflict, NotFound, Validation
from .context import Context


def create(ctx: Context, job_id: str, state: str = ApplicationState.DISCOVERED.value) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    existing = ctx.applications.get_by_job(job_id)
    if existing:
        raise Conflict("An application already exists for this job.", application_id=existing["id"])
    if state not in ApplicationState.__members__.values() and state not in {item.value for item in ApplicationState}:
        raise Validation(f"Unknown application state: {state}")
    app = ctx.applications.create(job_id, state)
    ctx.audit("application.created", "application", str(app["id"]), f"Created for {job.get('title')}")
    return app


def get(ctx: Context, app_id: str) -> dict[str, Any]:
    app = ctx.applications.get(app_id)
    if app is None:
        raise NotFound("Application")
    return app


def list_applications(ctx: Context, state: str = "", q: str = "") -> list[dict[str, Any]]:
    return ctx.applications.list_applications(state=state, q=q)


def transition(
    ctx: Context,
    app_id: str,
    target: str,
    *,
    note: str = "",
    channel: str = "",
    confirmation_ref: str = "",
    document_ids: list[str] | None = None,
    salary_expectation: str = "",
) -> dict[str, Any]:
    app = get(ctx, app_id)
    current = str(app.get("state") or "")
    require_transition(current, target)
    fields: dict[str, Any] = {}
    if channel:
        fields["channel"] = channel
    if confirmation_ref:
        fields["confirmation_ref"] = confirmation_ref
    if salary_expectation:
        fields["salary_expectation"] = salary_expectation
    if target == ApplicationState.APPLIED.value:
        documents = app.get("documents") or []
        if not documents:
            raise ApprovalRequired(
                "Mark as applied only after exporting documents and recording the exact versions."
            )
        has_approval = any(doc.get("approval_id") for doc in documents)
        if not has_approval:
            raise ApprovalRequired("The exported documents need an executed approval before marking applied.")
    if target == ApplicationState.WITHDRAWN.value and not note:
        note = "Withdrawn"
    updated = ctx.applications.transition(
        app_id,
        current,
        target,
        actor=ctx.actor,
        note=note,
        fields=fields,
    )
    if document_ids:
        for doc_id in document_ids:
            doc = ctx.documents.get(doc_id)
            if doc is None:
                raise NotFound("Document")
            ctx.applications.add_document(
                app_id,
                doc_id,
                role=str(doc.get("kind") or "other"),
                version=int(doc.get("version") or 1),
                channel=channel or "export",
                sha256=str(doc.get("content_sha256") or ""),
            )
    ctx.audit(
        "application.transitioned",
        "application",
        app_id,
        f"{current} -> {target}",
        {"note": note, "channel": channel},
    )
    return updated


def update(ctx: Context, app_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    updated = ctx.applications.update(app_id, fields)
    ctx.audit("application.updated", "application", app_id, "Application updated")
    return updated


def add_document(ctx: Context, app_id: str, document_id: str, *, role: str = "", channel: str = "", approval_id: str = "") -> dict[str, Any]:
    doc = ctx.documents.get(document_id)
    if doc is None:
        raise NotFound("Document")
    result = ctx.applications.add_document(
        app_id,
        document_id,
        role=role or str(doc.get("kind") or "other"),
        version=int(doc.get("version") or 1),
        channel=channel or "manual",
        sha256=str(doc.get("content_sha256") or ""),
        approval_id=approval_id,
    )
    ctx.audit("application.document", "application", app_id, f"Attached {doc.get('title')}")
    return result


def add_contact(ctx: Context, app_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    if not str(fields.get("name") or "").strip():
        raise Validation("Contact name is required")
    contact = ctx.applications.add_contact(app_id, fields)
    ctx.audit("application.contact", "application", app_id, f"Added contact {fields.get('name')}")
    return contact


def add_followup(ctx: Context, app_id: str, due_at: str, kind: str = "follow_up", note: str = "") -> dict[str, Any]:
    if not due_at:
        raise Validation("due_at is required")
    followup = ctx.applications.add_followup(app_id, due_at, kind, note)
    ctx.audit("followup.created", "application", app_id, f"{kind} due {due_at}")
    return followup


def update_followup(ctx: Context, followup_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    result = ctx.applications.update_followup(followup_id, fields)
    ctx.audit("followup.updated", "followup", followup_id, f"Status {result.get('status')}")
    return result


def due_followups(ctx: Context) -> list[dict[str, Any]]:
    return ctx.applications.due_followups(utc_now())

