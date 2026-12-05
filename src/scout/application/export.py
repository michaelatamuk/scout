"""Full local export (no secrets, no key material)."""

from __future__ import annotations

from typing import Any

from ..domain.clock import utc_now
from .context import Context


def export_payload(ctx: Context) -> dict[str, Any]:
    profile = ctx.profile.get() or {}
    return {
        "exported_at": utc_now(),
        "app": "scout",
        "version": "0.1.0",
        "profile": profile,
        "facts": ctx.profile.list_facts(include_archived=True),
        "cv_bases": ctx.profile.list_cv_bases(),
        "sources": ctx.jobs.list_sources(),
        "jobs": ctx.db.query("SELECT * FROM jobs ORDER BY created_at"),
        "job_origins": ctx.db.query("SELECT * FROM job_origins ORDER BY last_seen_at"),
        "job_requirements": ctx.db.query("SELECT * FROM job_requirements ORDER BY created_at"),
        "matches": ctx.db.query("SELECT * FROM matches ORDER BY created_at"),
        "match_evidence": ctx.db.query("SELECT * FROM match_evidence ORDER BY created_at"),
        "generated_documents": ctx.db.query("SELECT * FROM generated_documents ORDER BY created_at"),
        "document_claims": ctx.db.query("SELECT * FROM document_claims ORDER BY sort_order"),
        "document_claim_facts": ctx.db.query("SELECT * FROM document_claim_facts"),
        "document_claim_confirmations": ctx.db.query("SELECT * FROM document_claim_confirmations"),
        "document_exports": ctx.db.query("SELECT * FROM document_exports ORDER BY created_at"),
        "applications": ctx.db.query("SELECT * FROM applications ORDER BY created_at"),
        "application_events": ctx.db.query("SELECT * FROM application_events ORDER BY created_at"),
        "application_documents": ctx.db.query("SELECT * FROM application_documents ORDER BY created_at"),
        "application_contacts": ctx.db.query("SELECT * FROM application_contacts ORDER BY created_at"),
        "follow_ups": ctx.db.query("SELECT * FROM follow_ups ORDER BY due_at"),
        "interviews": ctx.db.query("SELECT * FROM interviews ORDER BY created_at"),
        "interview_questions": ctx.db.query("SELECT * FROM interview_questions ORDER BY sort_order"),
        "interview_study_topics": ctx.db.query("SELECT * FROM interview_study_topics ORDER BY seq"),
        "interview_study_reviews": ctx.db.query("SELECT * FROM interview_study_reviews ORDER BY created_at"),
        "interview_debriefs": ctx.db.query("SELECT * FROM interview_debriefs ORDER BY created_at"),
        "star_stories": ctx.db.query("SELECT * FROM star_stories ORDER BY created_at"),
        "company_research": ctx.db.query("SELECT * FROM company_research ORDER BY updated_at"),
        "offers": ctx.db.query("SELECT * FROM offers ORDER BY created_at"),
        "email_outbox": ctx.db.query("SELECT * FROM email_outbox ORDER BY created_at"),
        "email_inbox": ctx.db.query("SELECT * FROM email_inbox ORDER BY created_at"),
        "missions": ctx.db.query("SELECT * FROM missions ORDER BY created_at"),
        "mission_steps": ctx.db.query("SELECT * FROM mission_steps ORDER BY seq"),
        "mission_events": ctx.db.query("SELECT * FROM mission_events ORDER BY at"),
        "mission_artifacts": ctx.db.query("SELECT * FROM mission_artifacts ORDER BY created_at"),
        "career_plan": ctx.db.query("SELECT * FROM career_plan ORDER BY week_start"),
        "agent_suggestions": ctx.db.query("SELECT * FROM agent_suggestions ORDER BY created_at"),
        "agent_commitments": ctx.db.query("SELECT * FROM agent_commitments ORDER BY due_at"),
        "agent_runs": ctx.db.query("SELECT * FROM agent_runs ORDER BY created_at"),
        "agent_messages": ctx.db.query("SELECT * FROM agent_messages ORDER BY created_at"),
        "agent_tool_calls": ctx.db.query("SELECT * FROM agent_tool_calls ORDER BY started_at"),
        "agent_interrupts": ctx.db.query("SELECT * FROM agent_interrupts ORDER BY created_at"),
        "agent_artifacts": ctx.db.query("SELECT * FROM agent_artifacts ORDER BY created_at"),
        "approvals": ctx.db.query("SELECT * FROM approvals ORDER BY created_at"),
        "daily_briefs": ctx.db.query("SELECT * FROM daily_briefs ORDER BY brief_date"),
        "audit_log": ctx.db.query("SELECT * FROM audit_log ORDER BY at"),
        "job_runs": ctx.db.query("SELECT * FROM job_runs ORDER BY created_at"),
        "note": "Secrets and the local encryption key are intentionally excluded.",
    }
