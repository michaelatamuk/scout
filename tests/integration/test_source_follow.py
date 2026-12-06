from __future__ import annotations

from scout.application import sources


class FakeHttp:
    def get_json(self, url: str, params=None):
        if "boards-api.greenhouse.io" in url:
            return {"jobs": [{"id": 1}, {"id": 2}]}
        raise RuntimeError("not found")


def test_follow_company_adds_a_public_board(demo_ctx) -> None:
    result = sources.follow_company(demo_ctx, "Acme Cloud", http=FakeHttp())
    assert result["found"] is True
    assert result["existing"] is False
    assert result["available_jobs"] == 2
    assert result["source"]["adapter"] == "greenhouse"
    assert result["source"]["enabled"] is True
    again = sources.follow_company(demo_ctx, "Acme Cloud", http=FakeHttp())
    assert again["existing"] is True
    assert again["source"]["id"] == result["source"]["id"]
