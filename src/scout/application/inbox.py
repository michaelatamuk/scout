"""Local inbox: imported .eml messages and optional IMAP sync."""

from __future__ import annotations

import hashlib
import imaplib
from email import message_from_bytes, policy
from email.message import Message
from typing import Any

from ..domain.errors import ConfigError, NotFound, Validation
from .context import Context


def _decode_part(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not isinstance(payload, (bytes, bytearray)):
        return ""
    data = bytes(payload)
    charset = part.get_content_charset() or "utf-8"
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _body_text(message: Message) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                text = _decode_part(part)
                if text.strip():
                    return text
        for part in message.walk():
            if part.get_content_type() == "text/html":
                return _decode_part(part)
        return ""
    return _decode_part(message)


def _link_application(ctx: Context, subject: str, body: str, sender: str) -> tuple[str | None, str | None]:
    haystack = f"{subject}\n{body}\n{sender}".lower()
    matches = []
    for application in ctx.applications.list_applications():
        company = str(application.get("job_company") or "").lower()
        title = str(application.get("job_title") or "").lower()
        if (company and company in haystack) or (title and title in haystack):
            matches.append(application)
    if len(matches) == 1:
        application = matches[0]
        return str(application.get("id") or "") or None, str(application.get("job_id") or "") or None
    return None, None


def import_eml(
    ctx: Context,
    payload: bytes,
    *,
    source: str = "eml",
    filename: str = "message.eml",
) -> dict[str, Any]:
    message = message_from_bytes(payload, policy=policy.default)
    subject = str(message.get("subject") or "").strip() or filename
    sender = str(message.get("from") or "").strip()
    recipient = str(message.get("to") or "").strip()
    received_at = str(message.get("date") or "").strip()
    external_id = str(message.get("message-id") or "").strip() or hashlib.sha256(payload).hexdigest()
    existing = ctx.ops.find_inbox_external(source, external_id)
    if existing is not None:
        return existing
    body = _body_text(message)
    application_id, job_id = _link_application(ctx, subject, body, sender)
    record = ctx.ops.create_inbox_email(
        from_address=sender,
        to_address=recipient,
        subject=subject,
        body_text=body,
        received_at=received_at,
        source=source,
        external_id=external_id,
        application_id=application_id,
        job_id=job_id,
    )
    if application_id:
        ctx.ops.update_inbox_email(str(record["id"]), {"status": "linked"})
        record["status"] = "linked"
    ctx.audit("inbox.imported", "email", str(record["id"]), f"Imported email: {subject[:120]}")
    return record


def sync_imap(ctx: Context, limit: int = 20) -> dict[str, Any]:
    if not ctx.settings.email_enabled or not ctx.settings.imap_host or not ctx.settings.imap_user:
        raise Validation("IMAP is not configured. Set email.enabled, imap_host and imap_user in config.toml.")
    password = ctx.secret_value("imap_password")
    if not password:
        raise ConfigError("No IMAP password configured (secret imap_password).")
    imported = 0
    try:
        with imaplib.IMAP4_SSL(ctx.settings.imap_host, ctx.settings.imap_port) as client:
            client.login(ctx.settings.imap_user, password)
            client.select(ctx.settings.imap_folder or "INBOX")
            status, data = client.search(None, "UNSEEN")
            if status != "OK":
                raise ConfigError("IMAP search failed.")
            ids = (data[0] or b"").split()
            for raw_id in ids[-max(1, min(limit, 100)) :]:
                message_id = raw_id.decode() if isinstance(raw_id, bytes) else str(raw_id)
                status, payload = client.fetch(message_id, "(RFC822)")
                if status != "OK":
                    continue
                for part in payload:
                    if isinstance(part, tuple) and len(part) >= 2 and isinstance(part[1], (bytes, bytearray)):
                        import_eml(ctx, bytes(part[1]), source="imap", filename=f"imap-{message_id}.eml")
                        imported += 1
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(f"IMAP sync failed: {str(exc)[:300]}") from exc
    return {"imported": imported, "source": "imap"}


def list_inbox(ctx: Context, limit: int = 50) -> list[dict[str, Any]]:
    return ctx.ops.list_inbox(limit)


def mark(ctx: Context, email_id: str, status: str) -> dict[str, Any]:
    if status not in {"new", "linked", "archived", "read"}:
        raise Validation("Unknown inbox status.")
    record = ctx.ops.get_inbox_email(email_id)
    if record is None:
        raise NotFound("Email")
    return ctx.ops.update_inbox_email(email_id, {"status": status})
