from __future__ import annotations

from scout.agent.service import AgentService
from scout.application import offers
from scout.application.export import export_payload


def test_offer_comparison_and_negotiation(demo_ctx) -> None:
    low = offers.create(
        demo_ctx,
        {
            "company": "Low Co",
            "title": "Backend Engineer",
            "currency": "ILS",
            "base_salary": 30000,
            "period": "month",
            "growth_score": 2,
            "risk_score": 4,
            "commute_minutes": 60,
        },
    )
    high = offers.create(
        demo_ctx,
        {
            "company": "High Co",
            "title": "Senior Backend Engineer",
            "currency": "ILS",
            "base_salary": 45000,
            "bonus": 20000,
            "equity_value": 80000,
            "period": "month",
            "growth_score": 5,
            "risk_score": 2,
            "commute_minutes": 20,
            "decision_by": "2026-12-20",
        },
    )
    assert high["decision_by"] == "2026-12-20"
    result = offers.compare(demo_ctx)
    assert result["ranking"][0] == high["id"]
    assert result["best"]["company"] == "High Co"
    assert result["best"]["annual_value"] > 500000
    draft = offers.negotiation(demo_ctx, low["id"])
    assert draft["subject"]
    assert "base salary" in draft["body"]
    assert draft["target_base"]

    mission = offers.accept(demo_ctx, high["id"])
    assert mission["type"] == "onboarding"
    assert mission["status"] == "active"
    assert len(mission["steps"]) == 4
    assert mission["steps"][-1]["due_at"]
    accepted = offers.get(demo_ctx, high["id"])
    assert accepted["status"] == "accepted"
    assert accepted["onboarding_mission_id"] == mission["id"]
    again = offers.accept(demo_ctx, high["id"])
    assert again["id"] == mission["id"]
    payload = export_payload(demo_ctx)
    assert any(item["id"] == high["id"] for item in payload["offers"])


def test_offer_fx_normalizes_currencies(demo_ctx) -> None:
    offers.create(
        demo_ctx,
        {"company": "Local Co", "title": "Backend", "currency": "ILS", "base_salary": 30000},
    )
    usd = offers.create(
        demo_ctx,
        {
            "company": "US Co",
            "title": "Backend",
            "currency": "USD",
            "base_salary": 10000,
            "fx_rate": 3.7,
        },
    )
    result = offers.compare(demo_ctx)
    assert result["best"]["id"] == usd["id"]
    assert result["best"]["annual_value_base"] == 444000


def test_negotiation_practice_starts_a_run(demo_ctx, monkeypatch) -> None:
    offer = offers.create(demo_ctx, {"company": "Acme", "title": "Backend", "base_salary": 30000})
    service = AgentService(demo_ctx)
    started: dict[str, str] = {}
    monkeypatch.setattr(service, "start", lambda run_id: started.setdefault("id", run_id))
    run = service.negotiation_practice(offer["id"])
    assert run["kind"] == "negotiation"
    assert started["id"] == run["id"]
