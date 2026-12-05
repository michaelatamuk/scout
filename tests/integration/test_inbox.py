from __future__ import annotations

from scout.application import inbox


def sample_eml() -> bytes:
    return (
        b"From: recruiter@acme.test\n"
        b"To: dana@example.test\n"
        b"Subject: Interview for Senior Backend Engineer at Acme Cloud\n"
        b"Message-ID: <acme-interview-1@example.test>\n"
        b"Date: Thu, 04 Dec 2026 10:00:00 +0000\n"
        b"Content-Type: text/plain; charset=utf-8\n"
        b"\n"
        b"Hi Dana, we would like to schedule a call about your application at Acme Cloud.\n"
    )


def test_import_eml_links_to_application(demo_ctx) -> None:
    record = inbox.import_eml(demo_ctx, sample_eml())
    assert record["subject"].startswith("Interview for")
    assert record["status"] == "linked"
    assert record["application_id"]


def test_import_eml_is_idempotent(demo_ctx) -> None:
    first = inbox.import_eml(demo_ctx, sample_eml())
    second = inbox.import_eml(demo_ctx, sample_eml())
    assert first["id"] == second["id"]
    assert len(inbox.list_inbox(demo_ctx)) == 1
