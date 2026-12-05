"""A weekly review: what moved, what is stuck, and what to do next."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..domain.clock import is_due, utc_now, week_key
from . import offers as offer_service
from .context import Context


def build(ctx: Context) -> dict[str, Any]:
    week = week_key()
    applications = ctx.applications.list_applications()
    states = Counter(str(item.get("state") or "unknown") for item in applications)
    followups = ctx.applications.due_followups(utc_now())
    interviews = ctx.interviews.list_interviews(upcoming=True)
    missions = ctx.missions.list_missions(limit=100)
    active = [item for item in missions if item.get("status") in {"active", "waiting", "blocked"}]
    offers = offer_service.compare(ctx).get("offers") or []

    study_due: list[dict[str, Any]] = []
    for interview in interviews:
        for topic in ctx.interviews.study_topics(str(interview["id"])):
            if topic.get("status") != "confident" or is_due(topic.get("next_review_at")):
                study_due.append({**topic, "interview_id": interview["id"], "company": interview.get("job_company")})

    priorities: list[dict[str, Any]] = []
    if followups:
        priorities.append(
            {
                "kind": "follow_up",
                "title": f"Clear {len(followups)} due follow-up{'s' if len(followups) != 1 else ''}",
                "detail": "Send the ready drafts or record the outcome.",
                "href": "/applications",
            }
        )
    if interviews:
        first = interviews[0]
        priorities.append(
            {
                "kind": "interview",
                "title": f"Prepare for {first.get('job_company') or first.get('stage')}",
                "detail": f"{first.get('stage')} on {first.get('scheduled_at') or 'date not set'}.",
                "href": f"/interviews/{first['id']}",
            }
        )
    if study_due:
        priorities.append(
            {
                "kind": "study",
                "title": f"Review {len(study_due)} study topic{'s' if len(study_due) != 1 else ''}",
                "detail": "Start with the weakest topic on the next interview.",
                "href": f"/interviews/{study_due[0]['interview_id']}",
            }
        )
    if offers:
        best = offers[0]
        deadline = str(best.get("decision_by") or "")
        detail = f"Best package on your inputs: {best.get('currency')} {best.get('annual_value'):,.0f} a year."
        if deadline:
            detail = f"Decision due {deadline}. {detail}"
        priorities.append(
            {
                "kind": "offer",
                "title": f"Decide on {best.get('company')}",
                "detail": detail,
                "href": "/offers",
            }
        )
    waiting = [item for item in active if item.get("status") == "waiting"]
    if waiting:
        priorities.append(
            {
                "kind": "mission",
                "title": f"{len(waiting)} mission{'s' if len(waiting) != 1 else ''} waiting on you",
                "detail": "Unblock the decision or approval so the agent can continue.",
                "href": "/missions",
            }
        )

    lines = [
        f"# Week of {week}",
        "",
        "## Pipeline",
        f"- Applications: {len(applications)} total — "
        + ", ".join(f"{name} {count}" for name, count in sorted(states.items())),
        f"- Upcoming interviews: {len(interviews)}",
        f"- Active missions: {len(active)}",
        f"- Offers on the table: {len(offers)}",
        "",
        "## This week",
    ]
    if priorities:
        for item in priorities[:5]:
            lines.append(f"- **{item['title']}** — {item['detail']}")
    else:
        lines.append("- Nothing is overdue. Pick one mission and move it forward.")
    if study_due:
        lines.extend(["", "## Study list"])
        for topic in study_due[:5]:
            lines.append(f"- {topic.get('title')} ({topic.get('company') or 'interview'})")
    lines.extend(["", "Scout built this from your local records only."])
    summary = "\n".join(lines)
    plan = ctx.missions.set_career_plan(week, summary, priorities[:5])
    ctx.audit("review.weekly", "career_plan", str(plan.get("id") or week), f"Built weekly review for {week}")
    return {**plan, "week_start": week}


def current(ctx: Context) -> dict[str, Any]:
    return ctx.missions.get_career_plan(week_key()) or {}
