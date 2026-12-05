"""Matching use cases."""

from __future__ import annotations

from typing import Any

from ..domain.errors import NotFound
from ..domain.matching.extract import extract_requirements
from ..domain.matching.score import score_job
from .context import Context


def requirements_for(ctx: Context, job: dict[str, Any]) -> list[dict[str, Any]]:
    job_id = str(job["id"])
    existing = ctx.jobs.list_requirements(job_id)
    if existing:
        return existing
    profile_skills = [
        str(fact.get("title") or "") for fact in ctx.profile.list_facts() if fact.get("kind") == "skill"
    ]
    requirements = extract_requirements(str(job.get("description_text") or ""), profile_skills)
    ctx.jobs.replace_requirements(job_id, requirements)
    return ctx.jobs.list_requirements(job_id)


def run_match(ctx: Context, job_id: str, *, force: bool = False) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    if not force:
        existing = ctx.matches.latest(job_id)
        if existing:
            return existing
    requirements = requirements_for(ctx, job)
    overrides = ctx.matches.overrides(job_id)
    if overrides:
        requirements = [
            {**req, "kind": "nice_to_have"} if str(req["id"]) in overrides and req.get("kind") == "must_have" else req
            for req in requirements
        ]
    profile_data = ctx.profile.get() or {}
    facts = ctx.profile.list_facts()
    result = score_job(job, requirements, facts, profile_data)
    match = ctx.matches.save(
        job_id=job_id,
        score=result.score,
        potential=result.potential,
        verdict=result.verdict,
        components=[component.as_dict() for component in result.components],
        must_have_pass=result.must_have_pass,
        blocked_reason=result.blocked_reason,
        summary=result.summary,
        evidence=result.evidence,
    )
    ctx.audit(
        "match.computed",
        "job",
        job_id,
        f"Match {match.get('score')} ({match.get('verdict')}) for {job.get('title')}",
        {"potential": result.potential, "must_have_pass": result.must_have_pass},
    )
    return match


def latest(ctx: Context, job_id: str) -> dict[str, Any] | None:
    return ctx.matches.latest(job_id)


def feedback(ctx: Context, job_id: str, signal: str, reasons: list[str], note: str = "") -> dict[str, Any]:
    if signal not in {"good", "bad"}:
        from ..domain.errors import Validation

        raise Validation("feedback.signal must be good or bad")
    result = ctx.matches.add_feedback(job_id, signal, reasons, note)
    ctx.jobs.set_user_state(job_id, feedback=signal, feedback_reason=",".join(reasons))
    ctx.audit("match.feedback", "job", job_id, f"Feedback: {signal}", {"reasons": reasons, "note": note})
    return result


def override_must_have(ctx: Context, job_id: str, requirement_id: str, reason: str = "") -> dict[str, Any]:
    ctx.matches.add_override(job_id, requirement_id, reason)
    ctx.audit("match.override", "job", job_id, "Must-have corrected per job", {"requirement_id": requirement_id})
    return run_match(ctx, job_id, force=True)


def ensure_matches(ctx: Context, limit: int = 50) -> int:
    count = 0
    for job_id in ctx.matches.job_ids_for_match(limit):
        latest_match = ctx.matches.latest(job_id)
        if latest_match is None:
            run_match(ctx, job_id)
            count += 1
    return count
