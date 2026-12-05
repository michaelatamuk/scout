"""Local email outbox and optional SMTP delivery. Outbound calls are approval-gated."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from ..domain.errors import ConfigError, Validation
from .context import Context


def send(
    ctx: Context,
    *,
    to_address: str,
    subject: str,
    body: str,
    application_id: str | None = None,
    kind: str = "follow_up",
) -> dict[str, Any]:
    recipient = to_address.strip()
    if not recipient or "@" not in recipient:
        raise Validation("A valid recipient address is required.")
    if not subject.strip():
        raise Validation("A subject is required.")
    if not body.strip():
        raise Validation("A message body is required.")

    record = ctx.ops.create_email(
        application_id=application_id,
        kind=kind,
        to_address=recipient,
        subject=subject.strip(),
        body=body.strip(),
    )
    email_id = str(record["id"])
    message = EmailMessage()
    message["From"] = ctx.settings.smtp_user or "scout@localhost"
    message["To"] = recipient
    message["Subject"] = subject.strip()
    message.set_content(body.strip())

    outbox = ctx.settings.home / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    path = outbox / f"{email_id}.eml"
    path.write_bytes(message.as_bytes())

    if ctx.settings.smtp_enabled and ctx.settings.smtp_host:
        password = ctx.secret_value("smtp_password")
        try:
            context = ssl.create_default_context()
            if int(ctx.settings.smtp_port) == 465:
                with smtplib.SMTP_SSL(ctx.settings.smtp_host, ctx.settings.smtp_port, context=context, timeout=30) as smtp:
                    if ctx.settings.smtp_user:
                        smtp.login(ctx.settings.smtp_user, password)
                    smtp.send_message(message)
            else:
                with smtplib.SMTP(ctx.settings.smtp_host, ctx.settings.smtp_port, timeout=30) as smtp:
                    smtp.starttls(context=context)
                    if ctx.settings.smtp_user:
                        smtp.login(ctx.settings.smtp_user, password)
                    smtp.send_message(message)
        except Exception as exc:
            ctx.ops.mark_email(email_id, "failed", provider="smtp", error=str(exc)[:500])
            ctx.audit("email.failed", "email", email_id, f"SMTP delivery failed for {recipient}")
            raise ConfigError(f"SMTP delivery failed: {str(exc)[:300]}") from exc
        record = ctx.ops.mark_email(email_id, "sent", provider="smtp")
        ctx.audit("email.sent", "email", email_id, f"Sent to {recipient}")
    else:
        record = ctx.ops.mark_email(email_id, "outbox", provider="local-outbox")
        ctx.audit("email.outbox", "email", email_id, f"Saved to local outbox for {recipient}")

    return {**record, "path": str(Path(path))}


def list_outbox(ctx: Context, limit: int = 50) -> list[dict[str, Any]]:
    return ctx.ops.list_emails(limit)
