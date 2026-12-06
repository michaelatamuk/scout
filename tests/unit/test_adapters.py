from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from scout.adapters.sources.amazon import AmazonAdapter
from scout.adapters.sources.ashby import AshbyAdapter
from scout.adapters.sources.assisted import AssistedAdapter
from scout.adapters.sources.base import FetchContext
from scout.adapters.sources.greenhouse import GreenhouseAdapter
from scout.adapters.sources.lever import LeverAdapter
from scout.adapters.sources.rss import RSSAdapter
from scout.domain.normalize import normalize_job

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class FakeHttp:
    def __init__(self, payload=None, text: str = "") -> None:
        self.payload = payload
        self.text = text
        self.calls: list[tuple] = []

    def get_json(self, url, params=None):
        self.calls.append((url, params))
        return self.payload

    def get_text(self, url, params=None, max_bytes=5_000_000):
        self.calls.append((url, params))
        return self.text


def context(adapter: str, config: dict, http: FakeHttp) -> FetchContext:
    return FetchContext(
        source={"id": "src_1", "name": "Acme", "adapter": adapter, "config": config, "country_codes": ["IL"]},
        http=http,
        robots=None,
        secrets={},
        now=datetime.now(UTC),
        pack={},
    )


def test_amazon_maps_israel_jobs() -> None:
    payload = {
        "jobs": [
            {
                "id_icims": "123",
                "title": "Applied Scientist",
                "company_name": "Amazon",
                "job_path": "/en/jobs/123/applied-scientist",
                "location": "IL, Tel Aviv",
                "description": "Build ML systems.",
                "basic_qualifications": "Python and machine learning.",
                "posted_date": "October 6, 2026",
            }
        ]
    }
    result = AmazonAdapter().fetch(context("amazon", {"location": "Israel", "country": "ISR"}, FakeHttp(payload)))
    assert result.jobs[0].title == "Applied Scientist"
    assert result.jobs[0].location == "IL, Tel Aviv"
    assert result.jobs[0].url == "https://www.amazon.jobs/en/jobs/123/applied-scientist"
    assert result.jobs[0].posted_at == "2026-10-06"


def test_greenhouse_maps_fixture() -> None:
    payload = json.loads((FIXTURES / "greenhouse.json").read_text(encoding="utf-8"))
    http = FakeHttp(payload=payload)
    result = GreenhouseAdapter().fetch(context("greenhouse", {"board_token": "acme"}, http))
    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.title == "Senior Backend Engineer"
    assert job.external_id == "101"
    assert "Python" in job.description_text


def test_lever_maps_fixture() -> None:
    payload = json.loads((FIXTURES / "lever.json").read_text(encoding="utf-8"))
    http = FakeHttp(payload=payload)
    result = LeverAdapter().fetch(context("lever", {"site": "acme"}, http))
    assert result.jobs[0].title == "Backend Developer"
    assert result.jobs[0].location == "Remote - Israel"


def test_ashby_maps_fixture() -> None:
    payload = json.loads((FIXTURES / "ashby.json").read_text(encoding="utf-8"))
    http = FakeHttp(payload=payload)
    result = AshbyAdapter().fetch(context("ashby", {"board": "acme"}, http))
    assert result.jobs[0].title == "Staff Platform Engineer"
    assert result.jobs[0].posted_at.startswith("2026-12-02")


def test_rss_maps_fixture() -> None:
    text = (FIXTURES / "rss.xml").read_text(encoding="utf-8")
    http = FakeHttp(text=text)
    result = RSSAdapter().fetch(context("rss", {"feed_url": "https://example.test/feed", "company": "Acme"}, http))
    assert len(result.jobs) == 1
    assert result.jobs[0].title == "Backend Engineer"


def test_assisted_builds_search_url_without_fetch() -> None:
    adapter = AssistedAdapter()
    source = {
        "config": {"search_url_template": "https://www.alljobs.co.il/SearchResultsGuest.aspx?position={query}"},
    }
    url = adapter.search_url(source, query="backend developer")
    assert "backend+developer" in url
    assert url.startswith("https://www.alljobs.co.il/")


def test_normalize_job_marks_hybrid_and_salary() -> None:
    raw = type("R", (), {})()
    raw.external_id = "1"
    raw.title = "Backend Engineer"
    raw.company = "Acme"
    raw.url = "https://example.test/1"
    raw.location = "Tel Aviv, Israel"
    raw.description_text = "Hybrid role. Salary ₪45,000 - 60,000 per month. 5+ years of Python."
    raw.description_html = ""
    raw.posted_at = None
    raw.salary_min = None
    raw.salary_max = None
    raw.salary_currency = ""
    raw.salary_period = ""
    raw.remote_hint = ""
    raw.language = ""
    raw.employment_type = ""
    job = normalize_job(raw, {"id": "s", "name": "Acme", "country_codes": ["IL"]}, {"default_country": "IL", "cities": [{"name": "Tel Aviv", "aliases": ["תל אביב"], "country": "IL"}]})
    assert job["remote_mode"] == "hybrid"
    assert job["city"] == "Tel Aviv"
    assert job["country"] == "IL"
    assert job["salary_min"] == 45000
    assert job["seniority"] in {"senior", "unknown"}
