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


def draft_followup(ctx: Context, app_id: str, *, due_at: str = "", kind: str = "follow_up") -> dict[str, Any]:
    from ..domain.clock import plus_days

    app = get(ctx, app_id)
    job = ctx.jobs.get_job(str(app.get("job_id") or ""))
    if job is None:
        raise NotFound("Job")
    profile = ctx.profile.get() or {}
    person = profile.get("profile", {})
    facts = ctx.profile.list_facts()
    skills = [str(fact.get("title") or "") for fact in facts if fact.get("kind") == "skill"][:4]
    name = str(person.get("full_name") or "I")
    company = str(job.get("company") or "your team")
    title = str(job.get("title") or "the role")
    applied = str(app.get("applied_at") or "")
    when = f"on {applied[:10]}" if applied else "recently"
    draft = (
        f"Subject: Following up on {title} at {company}\n\n"
        f"Hi {company} team,\n\n"
        f"I applied for the {title} role {when} and remain very interested. "
        f"My background in {', '.join(skills) if skills else 'backend engineering'} maps well to the role, "
        f"and I would welcome the chance to discuss how I can help.\n\n"
        f"Best regards,\n{name}"
    )
    followup = ctx.applications.add_followup(
        app_id,
        due_at or plus_days(None, 7),
        kind or "follow_up",
        draft,
    )
    ctx.audit("followup.drafted", "application", app_id, f"Drafted follow-up for {title}")
    return {"followup": followup, "draft": draft}


def update_followup(ctx: Context, followup_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    result = ctx.applications.update_followup(followup_id, fields)
    ctx.audit("followup.updated", "followup", followup_id, f"Status {result.get('status')}")
    return result


def package(ctx: Context, app_id: str) -> dict[str, Any]:
    """Everything a human needs to submit the application on the employer site."""
    app = get(ctx, app_id)
    job = ctx.jobs.get_job(str(app.get("job_id") or ""))
    if job is None:
        raise NotFound("Job")
    profile_data = ctx.profile.get() or {}
    profile = profile_data.get("profile", {})
    preferences = profile_data.get("preferences", {})
    constraints = profile_data.get("constraints", {})
    facts = ctx.profile.list_facts()
    skills = [str(fact.get("title") or "") for fact in facts if fact.get("kind") == "skill"][:5]
    docs = ctx.documents.list_generated(application_id=app_id)
    current_docs = [
        {
            "id": doc.get("id"),
            "kind": doc.get("kind"),
            "title": doc.get("title"),
            "status": doc.get("status"),
            "sha256": doc.get("content_sha256"),
            "model_provider": doc.get("model_provider"),
        }
        for doc in docs
        if doc.get("status") in {"draft", "validated", "approved", "exported"}
    ]
    salary = ""
    if preferences.get("min_salary"):
        salary = f"I am targeting {preferences.get('min_salary')} {preferences.get('salary_currency') or ''} gross per month, and I am open to discussing the full package.".strip()
    else:
        salary = "I am open to discussing compensation based on the role and the total package."
    auth = ", ".join(str(item) for item in (constraints.get("work_authorization") or []))
    notice = constraints.get("notice_period_days")
    relocation = str(constraints.get("relocation") or "none")
    answers = [
        {
            "question": "Why are you interested in this role?",
            "answer": (
                f"I am interested in the {job.get('title')} role at {job.get('company')}. "
                f"My background in {', '.join(skills) if skills else 'backend engineering'} maps to the team's needs, "
                "and I want to keep working on problems of this shape."
            ),
            "source": "profile skills + job title",
        },
        {"question": "What are your salary expectations?", "answer": salary, "source": "preferences"},
        {
            "question": "Are you authorized to work here?",
            "answer": f"I have declared work authorization in: {auth}." if auth else "I can confirm my work authorization in the application.",
            "source": "constraints",
        },
        {
            "question": "What is your notice period?",
            "answer": f"I can start after {notice} days' notice." if notice else "My notice period can be confirmed during the process.",
            "source": "constraints",
        },
        {
            "question": "Are you open to relocation?",
            "answer": {
                "none": "I am not planning to relocate.",
                "within_country": "I am open to relocation within the country.",
                "international": "I am open to international relocation.",
            }.get(relocation, "I can discuss relocation for the right role."),
            "source": "constraints",
        },
        {
            "question": "Where can we find your profile?",
            "answer": " · ".join(
                part
                for part in (
                    str(profile.get("linkedin_url") or ""),
                    str(profile.get("github_url") or ""),
                    str(profile.get("website") or ""),
                )
                if part
            ) or "Available on request.",
            "source": "profile links",
        },
    ]
    return {
        "application": app,
        "job": {
            "id": job.get("id"),
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "url": job.get("url"),
            "apply_url": job.get("apply_url") or job.get("url"),
        },
        "documents": current_docs,
        "answers": answers,
        "checklist": [
            "Attach the latest CV.",
            "Attach the latest cover letter if the form allows it.",
            "Paste the answers you want to use.",
            "Open the employer page and submit it yourself.",
            "Record the confirmation reference in Scout.",
            "Schedule a follow-up.",
        ],
    }


def due_followups(ctx: Context) -> list[dict[str, Any]]:
    return ctx.applications.due_followups(utc_now())

