"""Offer comparison and negotiation drafts."""

from __future__ import annotations

from typing import Any

from ..domain.clock import plus_days
from ..domain.errors import NotFound, Validation
from . import missions as mission_service
from .context import Context


def create(ctx: Context, fields: dict[str, Any]) -> dict[str, Any]:
    company = str(fields.get("company") or "").strip()
    if not company:
        raise Validation("An offer needs a company.")
    salary = float(fields.get("base_salary") or 0)
    if salary < 0:
        raise Validation("Base salary cannot be negative.")
    for key in ("growth_score", "risk_score"):
        value = int(fields.get(key) or 3)
        if value < 1 or value > 5:
            raise Validation(f"{key} must be between 1 and 5.")
    offer = ctx.offers.create({**fields, "company": company})
    ctx.audit("offer.created", "offer", str(offer["id"]), f"Added offer from {company}")
    return offer


def get(ctx: Context, offer_id: str) -> dict[str, Any]:
    offer = ctx.offers.get(offer_id)
    if offer is None:
        raise NotFound("Offer")
    return offer


def list_offers(ctx: Context, status: str = "") -> list[dict[str, Any]]:
    return ctx.offers.list_offers(status=status)


def update(ctx: Context, offer_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    get(ctx, offer_id)
    offer = ctx.offers.update(offer_id, fields)
    ctx.audit("offer.updated", "offer", offer_id, "Offer updated")
    return offer


def _annual(offer: dict[str, Any]) -> float:
    base = float(offer.get("base_salary") or 0)
    if str(offer.get("period") or "month") == "month":
        base *= 12
    bonus = float(offer.get("bonus") or 0)
    equity = float(offer.get("equity_value") or 0) / max(1, int(offer.get("equity_years") or 4))
    return round(base + bonus + equity, 2)


def _annual_base(offer: dict[str, Any]) -> float:
    rate = float(offer.get("fx_rate") or 1)
    return round(_annual(offer) * rate, 2)


def _score(offer: dict[str, Any], max_annual: float) -> dict[str, Any]:
    annual = _annual_base(offer)
    comp = annual / max_annual if max_annual else 0
    commute = offer.get("commute_minutes")
    commute_score = max(0.0, 1 - float(commute) / 90) if commute is not None else 0.5
    remote = {"remote": 1.0, "hybrid": 0.7, "onsite": 0.4}.get(str(offer.get("remote_mode") or ""), 0.5)
    growth = int(offer.get("growth_score") or 3) / 5
    risk = (6 - int(offer.get("risk_score") or 3)) / 5
    total = 100 * (
        0.40 * comp + 0.15 * commute_score + 0.10 * remote + 0.20 * growth + 0.15 * risk
    )
    return {
        "annual_value": _annual(offer),
        "annual_value_base": annual,
        "score": round(total, 1),
        "breakdown": {
            "compensation": round(comp * 100, 1),
            "commute": round(commute_score * 100, 1),
            "remote": round(remote * 100, 1),
            "growth": round(growth * 100, 1),
            "risk": round(risk * 100, 1),
        },
    }


def compare(ctx: Context, offer_ids: list[str] | None = None) -> dict[str, Any]:
    offers = [get(ctx, offer_id) for offer_id in (offer_ids or [])] if offer_ids else list_offers(ctx)
    offers = [offer for offer in offers if offer.get("status") == "active"] or offers
    if not offers:
        return {"offers": [], "ranking": [], "best": None}
    max_annual = max(_annual_base(offer) for offer in offers) or 1
    scored = []
    for offer in offers:
        score = _score(offer, max_annual)
        scored.append({**offer, **score})
    scored.sort(key=lambda item: item["score"], reverse=True)
    best = scored[0]
    for index, item in enumerate(scored, 1):
        item["rank"] = index
        item["pros"] = []
        item["cons"] = []
        if item["annual_value_base"] == max_annual:
            item["pros"].append("Highest annual compensation.")
        if item["breakdown"]["commute"] >= 70:
            item["pros"].append("Short commute.")
        elif item["breakdown"]["commute"] <= 40:
            item["cons"].append("Long commute.")
        if item["breakdown"]["growth"] >= 80:
            item["pros"].append("Strong growth signal.")
        elif item["breakdown"]["growth"] <= 40:
            item["cons"].append("Limited growth signal.")
        if item["breakdown"]["risk"] <= 40:
            item["cons"].append("Higher risk signal.")
        if item is not best and item["annual_value_base"] < max_annual:
            item["cons"].append("Below the top offer on annual value.")
    return {
        "offers": scored,
        "ranking": [item["id"] for item in scored],
        "best": best,
    }


def accept(ctx: Context, offer_id: str, start_date: str = "") -> dict[str, Any]:
    offer = get(ctx, offer_id)
    existing = str(offer.get("onboarding_mission_id") or "")
    if existing:
        return mission_service.get(ctx, existing)
    company = str(offer.get("company") or "the company")
    title = str(offer.get("title") or "the role")
    requirements: list[str] = []
    job_id = str(offer.get("job_id") or "")
    if job_id:
        for item in ctx.jobs.list_requirements(job_id):
            skill = str(item.get("skill") or "").replace("_", " ").strip()
            if skill and skill not in requirements:
                requirements.append(skill)
    focus = ", ".join(requirements[:4]) or "the product and the team"
    base = start_date or None
    steps = [
        {
            "title": f"Confirm start date, schedule and first-week expectations for {title} at {company}",
            "owner": "human",
            "due_at": plus_days(base, 14),
            "input": {"phase": "before_day_1", "requirements": requirements[:6]},
        },
        {
            "title": f"Day 30: learn the product, the people and {focus}",
            "owner": "human",
            "due_at": plus_days(base, 30),
            "input": {"phase": "day_30", "requirements": requirements[:6]},
        },
        {
            "title": "Day 60: ship one small, visible improvement and ask for feedback",
            "owner": "human",
            "due_at": plus_days(base, 60),
            "input": {"phase": "day_60"},
        },
        {
            "title": "Day 90: own a measurable outcome and agree how success is measured",
            "owner": "human",
            "due_at": plus_days(base, 90),
            "input": {"phase": "day_90", "requirements": requirements[:6]},
        },
    ]
    mission = mission_service.create(
        ctx,
        type="onboarding",
        title=f"First 90 days at {company}",
        goal=(
            f"Start the {title} role at {company} well: learn the context, ship something visible, "
            "and agree on measurable success by day 90."
        ),
        success_criteria="A written 30/60/90 review with your manager and no open access or expectation gaps.",
        priority=2,
        constraints={"offer_id": offer_id, "company": company, "requirements": requirements[:6]},
        created_by="user",
    )
    mission_service.set_plan(ctx, str(mission["id"]), steps)
    ctx.offers.update(offer_id, {"status": "accepted", "onboarding_mission_id": str(mission["id"])})
    application_id = str(offer.get("application_id") or "")
    if application_id:
        ctx.applications.add_event(
            application_id,
            "offer",
            "offer",
            "offer.accepted",
            f"Offer accepted from {company}",
            ctx.actor,
            {"offer_id": offer_id, "mission_id": mission["id"]},
        )
    ctx.audit("offer.accepted", "offer", offer_id, f"Accepted offer from {company}")
    return mission_service.get(ctx, str(mission["id"]))


def negotiation(ctx: Context, offer_id: str) -> dict[str, str]:
    offer = get(ctx, offer_id)
    others = [item for item in list_offers(ctx) if item["id"] != offer_id]
    max_other = max((float(item.get("base_salary") or 0) for item in others), default=0)
    current = float(offer.get("base_salary") or 0)
    target = max(current, round(max_other * 1.05)) if max_other else round(current * 1.10)
    currency = str(offer.get("currency") or "ILS")
    company = str(offer.get("company") or "the company")
    title = str(offer.get("title") or "the role")
    body = (
        f"Hi {company} team,\n\n"
        f"Thank you for the offer for the {title} role. I am excited about the team and the work.\n\n"
        f"Based on the scope of the role and the market, I am targeting a base salary of "
        f"{target:,.0f} {currency}. If the base is fixed, I would be glad to discuss a sign-on bonus, "
        f"equity, an earlier review, or the start date.\n\n"
        f"Could you confirm what is possible?\n\n"
        f"Best regards,\nYour name"
    )
    return {
        "subject": f"Question about the {title} offer",
        "body": body,
        "target_base": f"{target:,.0f} {currency}",
        "current_base": f"{current:,.0f} {currency}",
        "levers": "base, sign-on bonus, equity, earlier review, start date",
    }
