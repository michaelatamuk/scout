"""Mission lifecycle and the daily career plan."""

from __future__ import annotations

import re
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
    "onboarding",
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
    "onboarding": [
        "Confirm the start date and the first-week schedule",
        "Learn the product, team, and codebase in the first 30 days",
        "Ship a small, visible improvement by day 60",
        "Own a measurable outcome and gather feedback by day 90",
    ],
}


def _step_owner(title: str) -> str:
    lowered = title.lower()
    if "human" in lowered or "user confirm" in lowered or "after user confirmation" in lowered:
        return "human"
    return "agent"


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
    steps = [{"title": item, "owner": _step_owner(item)} for item in DEFAULT_PLANS.get(type, [])]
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
    outcome: dict[str, Any] | None = None
    for run in mission.get("runs") or []:
        if run.get("status") != "succeeded" or run.get("kind") != "mission_step":
            continue
        messages = ctx.agent.messages(str(run["id"]), visible_only=True)
        for message in reversed(messages):
            if message.get("role") == "assistant" and str(message.get("content") or "").strip():
                content = str(message["content"])
                jobs: list[dict[str, Any]] = []
                for job_id in dict.fromkeys(re.findall(r"job_[A-Za-z0-9]+", content)):
                    job = ctx.jobs.get_job(job_id)
                    if job is None:
                        continue
                    match = ctx.matches.latest(job_id) or {}
                    requirements = {
                        str(item.get("id")): item for item in ctx.jobs.list_requirements(job_id)
                    }
                    strengths: list[str] = []
                    gaps: list[str] = []
                    for evidence in match.get("evidence") or []:
                        requirement = requirements.get(str(evidence.get("requirement_id"))) or {}
                        skill = str(requirement.get("skill") or "").replace("_", " ").strip()
                        if not skill:
                            continue
                        target = strengths if evidence.get("polarity") == "support" else gaps
                        if skill not in target:
                            target.append(skill)
                    jobs.append(
                        {
                            "id": job["id"],
                            "title": job.get("title"),
                            "company": job.get("company"),
                            "location": job.get("location"),
                            "remote_mode": job.get("remote_mode"),
                            "url": job.get("url"),
                            "score": match.get("score"),
                            "verdict": match.get("verdict"),
                            "summary": match.get("summary"),
                            "strengths": strengths[:4],
                            "gaps": gaps[:4],
                        }
                    )
                    if len(jobs) >= 3:
                        break
                outcome = {
                    "run_id": run["id"],
                    "content": content,
                    "finished_at": run.get("finished_at"),
                    "jobs": jobs,
                }
                break
        if outcome:
            break
    mission["outcome"] = outcome
    links: list[dict[str, Any]] = []
    for artifact in mission.get("artifacts") or []:
        if artifact.get("entity_type") != "mission":
            continue
        child = ctx.missions.get(str(artifact.get("entity_id") or ""))
        if child:
            links.append(
                {
                    "id": child["id"],
                    "type": child.get("type"),
                    "title": child.get("title"),
                    "goal": child.get("goal"),
                    "status": child.get("status"),
                }
            )
    mission["links"] = links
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


def mission_prompt(
    mission: dict[str, Any],
    step: dict[str, Any] | None = None,
    ctx: Context | None = None,
) -> str:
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
    if ctx is not None:
        data = ctx.profile.get() or {}
        profile = data.get("profile", {})
        preferences = data.get("preferences", {})
        constraints = data.get("constraints", {})
        lines.extend(["", "User context (stored; treat as current unless a tool result contradicts it):"])
        if profile.get("headline"):
            lines.append(f"- Headline: {profile.get('headline')}")
        roles = [item.get("title") if isinstance(item, dict) else str(item) for item in (preferences.get("target_roles") or [])]
        if roles:
            lines.append(f"- Target roles: {', '.join(item for item in roles if item)}")
        locations = [str(item) for item in (preferences.get("locations") or [])]
        if locations:
            lines.append(f"- Locations: {', '.join(locations)}")
        modes = preferences.get("remote_modes") or []
        if modes:
            lines.append(f"- Work setup: {', '.join(str(item) for item in modes)}")
        if preferences.get("min_salary"):
            lines.append(f"- Salary floor: {preferences.get('min_salary')} {preferences.get('salary_currency') or ''}".strip())
        auth = constraints.get("work_authorization") or []
        if auth:
            lines.append(f"- Work authorization: {', '.join(str(item) for item in auth)}")
        commute = constraints.get("max_commute_minutes")
        if commute:
            lines.append(f"- Max commute: {commute} minutes")
        if any("tel aviv" in item.lower() for item in locations) and int(commute or 45) >= 30:
            lines.append(
                "- Greater Tel Aviv is within the commute limit for this user: include Herzliya, Ramat Gan and "
                "Givatayim when Tel Aviv city alone has no qualifying matches. State the assumption; do not ask."
            )
    if mission.get("type") == "follow_up":
        lines.extend(
            [
                "",
                "Use applications action=draft_followup to create the draft, then email_send to queue it.",
                "email_send is outbound and will pause for human approval; do not bypass the interrupt.",
            ]
        )
    if mission.get("type") == "application":
        lines.extend(
            [
                "",
                "When composing documents, use documents_compose with use_model=true for the cover letter.",
                "The CV may stay deterministic. Both must pass claims validation before approval.",
            ]
        )
    if mission.get("type") == "role_evaluation":
        lines.extend(
            [
                "",
                "If the recommendation is apply, you must call the missions tool with action=create_application and",
                "the exact job id in this run. Do not wait for the user to ask. Do not submit anything; the",
                "application mission will stop at the approval and human-submit steps.",
            ]
        )
    if step:
        lines.extend(
            [
                "",
                f"CURRENT STEP: {step.get('title')}",
                "Advance this step using tools. Prefer a safe, compliant default over asking.",
                "Do not re-ask the user to confirm stored salary, location, seniority or work authorization.",
                "If a nearby city is within the commute limit and the strict city has no matches, include it and say so.",
                "If an outbound action is required, request approval and stop.",
                "Ask only when a missing value blocks the step or the choice is irreversible.",
            ]
        )
    else:
        lines.append("")
        lines.append("Decide the next safe step, execute it, or ask for an approval only if required.")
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

