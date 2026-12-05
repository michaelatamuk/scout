"""First-run onboarding: status, import helpers, and completion."""

from __future__ import annotations

from typing import Any

from ..domain.clock import day_key
from . import missions as mission_service
from . import profile as profile_service
from .context import Context


def status(ctx: Context) -> dict[str, Any]:
    profile_data = ctx.profile.get() or {}
    profile = profile_data.get("profile", {})
    preferences = profile_data.get("preferences", {})
    constraints = profile_data.get("constraints", {})
    facts = ctx.profile.list_facts()
    missions = ctx.missions.list_missions(limit=10)
    completed_at = str(profile.get("onboarding_completed_at") or "")
    # A skipped onboarding that left the profile blank must not unlock an empty
    # cockpit. Keep the gate until there is at least a name or one fact.
    needed = not facts and not str(profile.get("full_name") or "").strip()
    target_roles = preferences.get("target_roles") or []
    if not facts:
        next_step = "import"
    elif not target_roles:
        next_step = "target"
    elif not missions:
        next_step = "mission"
    else:
        next_step = "done"
    return {
        "needed": needed,
        "completed_at": completed_at,
        "next": next_step,
        "profile": profile,
        "preferences": preferences,
        "constraints": constraints,
        "completeness": profile_service.completeness(ctx),
        "facts": len(facts),
        "missions": len(missions),
        "has_model_key": bool(ctx.secret_meta("llm_api_key").get("configured")),
    }


def complete(ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
    had_no_facts = not ctx.profile.list_facts()
    identity = payload.get("identity") or {}
    preferences = payload.get("preferences") or {}
    constraints = payload.get("constraints") or {}
    proposals = payload.get("proposals") or []

    if identity:
        ctx.profile.update_profile(identity)
    if preferences:
        ctx.profile.update_preferences(preferences)
    if constraints:
        ctx.profile.update_constraints(constraints)

    facts = profile_service.accept_proposals(ctx, proposals) if proposals else []

    mission = None
    if payload.get("create_mission", True):
        profile_data = ctx.profile.get() or {}
        profile = profile_data.get("profile", {})
        prefs = profile_data.get("preferences", {})
        role = _first_role(prefs.get("target_roles")) or str(profile.get("headline") or "").strip()
        location = _first_location(prefs.get("locations")) or str(profile.get("location") or "").strip()
        title = str(payload.get("title") or "").strip() or (
            f"Find a {role} role" if role else "Run my first career scan"
        )
        goal = str(payload.get("goal") or "").strip() or _goal(role, location)
        mission = mission_service.create(
            ctx,
            type=str(payload.get("mission_type") or "market_scan"),
            title=title,
            goal=goal,
            priority=3,
            created_by="user",
        )
        mission = mission_service.get(ctx, str(mission["id"]))

    ctx.profile.mark_onboarding_complete()
    if had_no_facts:
        ctx.ops.delete_brief(day_key())
        for mission in ctx.missions.list_missions(status="active", limit=20):
            if str(mission.get("title") or "") == "Run my first career scan":
                ctx.missions.update(str(mission["id"]), {"status": "abandoned"})
    ctx.audit("onboarding.completed", "profile", "profile_me", "Completed first-run onboarding")
    return {
        "facts": facts,
        "mission": mission,
        "profile": ctx.profile.get() or {},
        "completeness": profile_service.completeness(ctx),
    }


def skip(ctx: Context) -> dict[str, Any]:
    mission = mission_service.create(
        ctx,
        type="market_scan",
        title="Run my first career scan",
        goal="Find roles that fit my experience and preferences, evaluate the strongest matches, and prepare the first application.",
        priority=3,
        created_by="user",
    )
    ctx.profile.mark_onboarding_complete()
    ctx.audit("onboarding.skipped", "profile", "profile_me", "Skipped first-run onboarding")
    return {
        "mission": mission_service.get(ctx, str(mission["id"])),
        "profile": ctx.profile.get() or {},
        "completeness": profile_service.completeness(ctx),
    }


def _first_role(roles: Any) -> str:
    if not isinstance(roles, list):
        return ""
    for role in roles:
        if isinstance(role, dict) and role.get("title"):
            return str(role["title"]).strip()
        if isinstance(role, str) and role.strip():
            return role.strip()
    return ""


def _first_location(locations: Any) -> str:
    if isinstance(locations, list):
        for location in locations:
            if isinstance(location, str) and location.strip():
                return location.strip()
    return ""


def _goal(role: str, location: str) -> str:
    if role and location:
        return f"Find {role} roles in {location}, evaluate the strongest matches, and prepare the first application."
    if role:
        return f"Find {role} roles, evaluate the strongest matches, and prepare the first application."
    return "Find roles that fit my experience and preferences, evaluate the strongest matches, and prepare the first application."
