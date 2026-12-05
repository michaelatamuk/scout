"""Offer comparison and negotiation drafts."""

from __future__ import annotations

from typing import Any

from ..domain.errors import NotFound, Validation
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


def _score(offer: dict[str, Any], max_annual: float) -> dict[str, Any]:
    annual = _annual(offer)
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
        "annual_value": annual,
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
    max_annual = max(_annual(offer) for offer in offers) or 1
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
        if item["annual_value"] == max_annual:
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
        if item is not best and item["annual_value"] < max_annual:
            item["cons"].append("Below the top offer on annual value.")
    return {
        "offers": scored,
        "ranking": [item["id"] for item in scored],
        "best": best,
    }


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
