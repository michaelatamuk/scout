"""Approval requests, decisions, and execution."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from ..domain.approvals import (
    approval_summary,
    content_hash,
    is_expired,
    payload_hash,
    require_executable,
    require_human,
    require_payload_match,
)
from ..domain.clock import utc_now
from ..domain.enums import ApprovalKind, ApprovalStatus, DocumentStatus
from ..domain.errors import Conflict, NotFound, StateError, Validation
from ..domain.urls import assert_public_url
from .context import Context


def _expiry(days: int = 7) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).replace(microsecond=0).isoformat()


def _safe_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in value.lower())
    return "-".join(part for part in cleaned.split("-") if part)[:80] or "document"


def request_approval(
    ctx: Context,
    *,
    kind: str,
    title: str,
    payload: dict[str, Any],
    summary: str = "",
    preview_md: str = "",
    risk_notes: list[str] | None = None,
    job_id: str | None = None,
    application_id: str | None = None,
    document_id: str | None = None,
    ttl_days: int = 7,
) -> dict[str, Any]:
    approval = ctx.approvals.create(
        {
            "kind": kind,
            "title": title,
            "summary": summary,
            "payload": payload,
            "preview_md": preview_md,
            "risk_notes": risk_notes or [],
            "payload_hash": payload_hash(kind, payload),
            "requested_by": ctx.actor,
            "job_id": job_id,
            "application_id": application_id,
            "document_id": document_id,
            "expires_at": _expiry(ttl_days),
        }
    )
    ctx.audit("approval.requested", "approval", approval["id"], title, {"kind": kind})
    return approval


def _document_ready(ctx: Context, doc: dict[str, Any]) -> None:
    for claim in doc.get("claims", []):
        validation = claim.get("validation")
        if validation == "rejected":
            raise Validation(
                "This document contains a rejected claim and cannot be approved.",
                claim_id=claim.get("id"),
                explanation=claim.get("explanation"),
            )
        if validation == "needs_review" and not claim.get("confirmation"):
            raise Validation(
                "This document contains a claim that needs your confirmation.",
                claim_id=claim.get("id"),
                explanation=claim.get("explanation"),
            )


def request_export_approval(
    ctx: Context,
    document_ids: list[str],
    *,
    formats: list[str] | None = None,
    note: str = "",
) -> dict[str, Any]:
    formats = formats or ["md", "html", "pdf"]
    docs = []
    for document_id in document_ids:
        doc = ctx.documents.get(document_id)
        if doc is None:
            raise NotFound("Document")
        if doc.get("status") in {"approved", "exported"} and doc.get("frozen_at"):
            docs.append(doc)
            continue
        _document_ready(ctx, doc)
        docs.append(doc)
    if not docs:
        raise Validation("No documents selected")
    app_id = docs[0].get("application_id")
    job_id = docs[0].get("job_id")
    payload = {
        "document_ids": [doc["id"] for doc in docs],
        "versions": [int(doc.get("version") or 1) for doc in docs],
        "content_sha256": [str(doc.get("content_sha256") or content_hash(str(doc.get("content_md") or ""))) for doc in docs],
        "diff_sha256": [str(doc.get("diff_sha256") or "") for doc in docs],
        "formats": formats,
        "job_id": job_id,
        "application_id": app_id,
    }
    risk_notes = [
        "No application is submitted by Scout. You open the original page and submit it yourself.",
        "The ATS may ask for a salary expectation; this export does not include one.",
    ]
    if app_id:
        app = ctx.applications.get(str(app_id))
        if app and not app.get("salary_expectation"):
            risk_notes.append("No salary expectation is recorded on the application.")
    preview_parts = []
    for doc in docs:
        preview_parts.append(f"### {doc.get('title')}\n\n{doc.get('content_md')}")
    approval = request_approval(
        ctx,
        kind=ApprovalKind.EXPORT_DOCUMENT.value,
        title=f"Export {len(docs)} document(s) for {docs[0].get('title', 'application')}",
        payload=payload,
        summary=note or "Export the exact document versions shown in the preview.",
        preview_md="\n\n---\n\n".join(preview_parts),
        risk_notes=risk_notes,
        job_id=str(job_id) if job_id else None,
        application_id=str(app_id) if app_id else None,
        document_id=str(docs[0]["id"]),
    )
    for doc in docs:
        ctx.documents.freeze(str(doc["id"]))
    return approval


def decide(ctx: Context, approval_id: str, decision: str, note: str = "", actor: str | None = None) -> dict[str, Any]:
    principal = actor or ctx.actor or "web-user"
    require_human(principal)
    approval = ctx.approvals.get(approval_id)
    if approval is None:
        raise NotFound("Approval")
    if approval.get("status") != ApprovalStatus.PENDING.value:
        raise StateError(f"Approval is already {approval.get('status')}.")
    if is_expired(str(approval.get("expires_at") or "")):
        ctx.approvals.update(approval_id, {"status": "expired"})
        raise StateError("Approval has expired; request a new one.")
    if decision not in {"approve", "reject"}:
        raise Validation("decision must be approve or reject")
    status = ApprovalStatus.APPROVED.value if decision == "approve" else ApprovalStatus.REJECTED.value
    updated = ctx.approvals.update(
        approval_id,
        {
            "status": status,
            "decided_at": utc_now(),
            "decided_by": principal,
            "decision_note": note,
        },
    )
    if status == ApprovalStatus.APPROVED.value:
        payload = updated.get("payload") or {}
        for document_id in payload.get("document_ids") or []:
            ctx.documents.set_status(str(document_id), DocumentStatus.APPROVED.value, approval_id=approval_id)
    ctx.audit(
        "approval.decided",
        "approval",
        approval_id,
        f"{decision}: {updated.get('title')}",
        {"note": note, "actor": principal},
    )
    return updated


def _pdf_font() -> str:
    from pathlib import Path

    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return ""


def _pdf_bytes(doc: dict[str, Any]) -> bytes:
    try:
        from fpdf import FPDF
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise StateError("PDF export requires fpdf2.") from exc

    text = str(doc.get("content_md") or "")
    if not text.strip():
        raise StateError("Document has no Markdown content to convert to PDF.")
    font_path = _pdf_font()
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()
    if font_path:
        pdf.add_font("Scout", "", font_path)
        family = "Scout"
    else:
        family = "Helvetica"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            pdf.ln(3)
            continue
        size = 11
        if line.startswith("# "):
            line = line[2:].strip()
            size = 18
        elif line.startswith("## "):
            line = line[3:].strip()
            size = 14
        elif line.startswith("### "):
            line = line[4:].strip()
            size = 12
        elif line.startswith(("- ", "* ")):
            line = "• " + line[2:].strip()
        line = line.replace("**", "").replace("__", "")
        if not font_path:
            line = line.encode("latin-1", "replace").decode("latin-1")
        pdf.set_font(family, size=size)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 6, line)
        pdf.set_x(pdf.l_margin)
    return bytes(pdf.output())


def _write_export(ctx: Context, doc: dict[str, Any], fmt: str, approval_id: str) -> dict[str, Any]:
    day = datetime.now(UTC).date().isoformat()
    directory = ctx.settings.exports_dir / day / str(doc["id"])
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_name(str(doc.get('title') or 'document'))}.{fmt}"
    path = directory / filename
    tmp = path.with_suffix(path.suffix + ".tmp")
    if fmt == "pdf":
        tmp.write_bytes(_pdf_bytes(doc))
    else:
        content = str(doc.get("content_md") or "") if fmt == "md" else str(doc.get("content_html") or "")
        if not content:
            raise StateError(f"Document {doc.get('id')} has no {fmt} content.")
        tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    ctx.documents.add_export(str(doc["id"]), fmt, str(path), digest, approval_id)
    return {"format": fmt, "path": str(path), "sha256": digest}


def execute(ctx: Context, approval_id: str, *, confirm: bool = False) -> dict[str, Any]:
    approval = ctx.approvals.get(approval_id)
    if approval is None:
        raise NotFound("Approval")
    if approval.get("status") == ApprovalStatus.EXECUTED.value:
        return {"approval": approval, "result": approval.get("execution_result", {})}
    require_executable(str(approval.get("status")), str(approval.get("expires_at") or ""))
    if not confirm:
        raise Validation("Execution requires confirm=true")
    kind = str(approval.get("kind"))
    payload = approval.get("payload") or {}
    expected = payload_hash(kind, payload)
    require_payload_match(str(approval.get("payload_hash") or ""), expected)
    result: dict[str, Any] = {}
    if kind == ApprovalKind.EXPORT_DOCUMENT.value:
        files = []
        for index, document_id in enumerate(payload.get("document_ids") or []):
            doc = ctx.documents.get(str(document_id))
            if doc is None:
                raise NotFound("Document")
            expected_content = str((payload.get("content_sha256") or [""])[index] if index < len(payload.get("content_sha256") or []) else "")
            if expected_content and expected_content != str(doc.get("content_sha256") or content_hash(str(doc.get("content_md") or ""))):
                raise StateError("Document content changed after approval; request a new approval.")
            for fmt in payload.get("formats") or ["md", "html", "pdf"]:
                files.append(_write_export(ctx, doc, str(fmt), approval_id))
                ctx.documents.set_status(str(document_id), DocumentStatus.EXPORTED.value, approval_id=approval_id)
            app_id = payload.get("application_id") or doc.get("application_id")
            if app_id and files:
                ctx.applications.add_document(
                    str(app_id),
                    str(document_id),
                    role=str(doc.get("kind") or "cv"),
                    version=int(doc.get("version") or 1),
                    channel="export",
                    file_path=str(files[-1]["path"]),
                    sha256=str(files[-1]["sha256"]),
                    approval_id=approval_id,
                )
        result = {"files": files}
    elif kind == ApprovalKind.SUBMIT_APPLICATION.value:
        url = str(payload.get("url") or "")
        assert_public_url(url)
        result = {
            "mode": "open_url",
            "url": url,
            "instructions": "Open the application page and submit it yourself. Scout records that you opened it, not that it was submitted.",
        }
    elif kind == ApprovalKind.SEND_EMAIL.value:
        to = str(payload.get("to") or "")
        subject = str(payload.get("subject") or "")
        body = str(payload.get("body") or "")
        if any(token in to for token in ("\n", "\r", ",", ";")) or "cc" in payload or "bcc" in payload:
            raise Validation("Email payload has more than one recipient or an invalid header.")
        result = {"mode": "mailto", "to": to, "subject": subject, "body": body, "sent": False}
    else:
        raise Validation(f"Unsupported approval kind: {kind}")
    updated = ctx.approvals.update(
        approval_id,
        {
            "status": ApprovalStatus.EXECUTED.value,
            "executed_at": utc_now(),
            "execution_result": result,
        },
    )
    ctx.audit(
        "approval.executed",
        "approval",
        approval_id,
        f"Executed {kind}",
        {"files": result.get("files", []), "mode": result.get("mode")},
    )
    return {"approval": updated, "result": result}


def approve_and_export(
    ctx: Context, document_ids: list[str], *, formats: list[str] | None = None, note: str = ""
) -> dict[str, Any]:
    approval = request_export_approval(ctx, document_ids, formats=formats, note=note)
    decide(ctx, str(approval["id"]), "approve", note)
    executed = execute(ctx, str(approval["id"]), confirm=True)
    return {"approval": approval_summary(executed["approval"]), "result": executed["result"]}


def cancel(ctx: Context, approval_id: str, note: str = "") -> dict[str, Any]:
    approval = ctx.approvals.get(approval_id)
    if approval is None:
        raise NotFound("Approval")
    if approval.get("status") not in {"pending", "approved"}:
        raise Conflict("Only a pending or approved-but-unexecuted approval can be cancelled.")
    updated = ctx.approvals.update(
        approval_id,
        {"status": "rejected", "decided_at": utc_now(), "decided_by": ctx.actor, "decision_note": note or "cancelled"},
    )
    ctx.audit("approval.cancelled", "approval", approval_id, "Approval cancelled", {"note": note})
    return updated
