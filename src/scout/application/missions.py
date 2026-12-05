"""Mission lifecycle and the daily career plan."""

from __future__ import annotations

from typing import Any

from ..domain.clock import day_key, utc_now
from ..domain.errors import NotFound, Validation
from .context import Context

MISSION_TYPES = {
    "positioning",
    "market_scan",
    "role_evaluation",
    "application",
    "follow_up",
    "interview_prep",
    "outcome_learning",
    "source_repair",
}

DEFAULT_PLANS: dict[str, list[str]] = {
    "positioning": [
        "Review the current profile and CV bases",
        "Interview the user for missing evidence and constraints",
        "Propose a positioning and target-role strategy",
        "Ask the user to confirm changes",
    ],
    "market_scan": [
        "Review source coverage and health",
        "Scan fetchable sources",
        "Deduplicate and evaluate new roles",
        "Propose the strongest roles for a role-evaluation mission",
    ],
    "role_evaluation": [
        "Read the job and its requirements",
        "Compare requirements with profile evidence",
        "Explain fit, gaps, and risks",
        "Recommend apply / defer / skip",
    ],
    "application": [
        "Confirm the job is worth applying to",
        "Draft and validate the CV and cover letter",
        "Request approval for the exact document versions",
        "Open the application page; the human submits",
        "Record what was sent and schedule a follow-up",
    ],
    "follow_up": [
        "Review due and stale applications",
        "Draft a follow-up for each",
        "Request approval before sending",
        "Record the outcome and next action",
    ],
    "interview_prep": [
        "Read the role, stage, and interviewers",
        "Gather role-specific requirements and gaps",
        "Build STAR stories from real facts",
        "Research the company with sources",
        "Run a practice loop and capture notes",
    ],
    "outcome_learning": [
        "Review outcomes and feedback",
        "Identify patterns in sources, documents, and fit",
        "Propose strategy changes",
        "Ask the user to confirm",
    ],
    "source_repair": [
        "Diagnose the source failure category",
        "Test a safe config",
        "Propose the fix",
        "Apply after user confirmation",
    ],
}


def create(
    ctx: Context,
    *,
    type: str,
    title: str,
    goal: str,
    success_criteria: str = "",
    priority: int = 3,
    constraints: dict[str, Any] | None = None,
    created_by: str = "user",
) -> dict[str, Any]:
    if type not in MISSION_TYPES:
        raise Validation(f"Unknown mission type: {type}")
    steps = [{"title": item} for item in DEFAULT_PLANS.get(type, [])]
    mission = ctx.missions.create(
        type=type,
        title=title,
        goal=goal,
        success_criteria=success_criteria,
        priority=priority,
        status="active" if created_by == "user" else "proposed",
        constraints=constraints,
        created_by=created_by,
        steps=steps,
    )
    ctx.audit("mission.created", "mission", str(mission["id"]), f"Created mission: {title}")
    return mission


def get(ctx: Context, mission_id: str) -> dict[str, Any]:
    mission = ctx.missions.get(mission_id)
    if mission is None:
        raise NotFound("Mission")
    mission["next_action"] = ctx.missions.next_action(mission_id)
    return mission


def list_missions(ctx: Context, *, status: str = "", type: str = "") -> list[dict[str, Any]]:
    return ctx.missions.list_missions(status=status, type=type)


def update(ctx: Context, mission_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    status = fields.get("status")
    if status and status not in {"proposed", "active", "waiting", "blocked", "done", "abandoned"}:
        raise Validation(f"Unknown mission status: {status}")
    mission = ctx.missions.update(mission_id, fields)
    ctx.audit("mission.updated", "mission", mission_id, f"Updated mission: {', '.join(fields)}")
    return mission


def set_plan(ctx: Context, mission_id: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
    get(ctx, mission_id)
    ctx.db.execute("DELETE FROM mission_steps WHERE mission_id = ?", (mission_id,))
    for index, step in enumerate(steps):
        ctx.missions.add_step(
            mission_id,
            title=str(step.get("title") or f"Step {index + 1}"),
            owner=str(step.get("owner") or "agent"),
            due_at=step.get("due_at"),
            seq=index + 1,
            input_data=step.get("input"),
        )
    ctx.missions.add_event(
        mission_id, "mission.planned", f"Agent planned {len(steps)} steps", data={"steps": len(steps)}
    )
    return get(ctx, mission_id)


def complete_step(ctx: Context, mission_id: str, step_id: str, note: str = "") -> dict[str, Any]:
    step = ctx.missions.update_step(step_id, {"status": "done", "output": {"note": note}})
    ctx.missions.add_event(
        mission_id, "step.completed", f"Completed: {step.get('title')}", actor=ctx.actor, data={"note": note}
    )
    return step


def mission_prompt(mission: dict[str, Any], step: dict[str, Any] | None = None) -> str:
    lines = [
        f"MISSION: {mission.get('title')}",
        f"Type: {mission.get('type')}",
        f"Goal: {mission.get('goal')}",
        f"Success criteria: {mission.get('success_criteria') or 'not specified'}",
        f"Status: {mission.get('status')}",
        "Plan:",
    ]
    for item in mission.get("steps", []):
        lines.append(f"- [{item.get('status')}] {item.get('seq')}. {item.get('title')} ({item.get('owner')})")
    if step:
        lines.extend(
            [
                "",
                f"CURRENT STEP: {step.get('title')}",
                "Advance this step using tools. If it requires an outbound action, request approval and stop.",
                "If information is missing, ask the user.",
            ]
        )
    else:
        lines.append("")
        lines.append("Decide the next safe step, execute it, or ask the user/approval.")
    return "\n".join(lines)


def chief_of_staff_prompt(ctx: Context) -> str:
    missions = list_missions(ctx, status="active")
    waiting = list_missions(ctx, status="waiting")
    due = ctx.missions.due_commitments(utc_now())
    approvals = ctx.approvals.list(status="pending", limit=20)
    followups = ctx.applications.due_followups(utc_now())
    lines = [
        "You are running Scout's daily chief-of-staff review.",
        f"Date: {day_key()}",
        f"Active missions: {len(missions)}; waiting: {len(waiting)}; pending approvals: {len(approvals)}; due follow-ups: {len(followups)}; due commitments: {len(due)}.",
        "",
        "Active missions:",
    ]
    for mission in missions:
        lines.append(
            f"- {mission.get('id')} Â· {mission.get('title')} Â· {mission.get('type')} Â· priority {mission.get('priority')}"
        )
    lines.append("")
    lines.append("Use missions_list/missions_get, approvals_list, applications_list and sources_health.")
    lines.append("Produce a short plan: 3 decisions for the user, one recommended action, and any mission step you can safely advance.")
    lines.append("Do not send or submit anything; outbound actions require approval.")
    return "\n".join(lines)

