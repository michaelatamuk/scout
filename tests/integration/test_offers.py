from __future__ import annotations

from scout.application import offers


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
        },
    )
    result = offers.compare(demo_ctx)
    assert result["ranking"][0] == high["id"]
    assert result["best"]["company"] == "High Co"
    assert result["best"]["annual_value"] > 500000
    draft = offers.negotiation(demo_ctx, low["id"])
    assert draft["subject"]
    assert "base salary" in draft["body"]
    assert draft["target_base"]
