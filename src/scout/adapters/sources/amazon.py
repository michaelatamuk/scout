"""Amazon Jobs public search API (Israel locations)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar

from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


class AmazonAdapter:
    adapter_type: ClassVar[str] = "amazon"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        return None

    def fetch(self, ctx: FetchContext) -> FetchResult:
        query = str(ctx.config("query") or "").strip()
        location = str(ctx.config("location") or "Israel")
        country = str(ctx.config("country") or "ISR")
        payload = ctx.http.get_json(
            "https://www.amazon.jobs/en/search.json",
            params={
                "base_query": query,
                "loc_query": location,
                "country": country,
                "result_limit": min(ctx.max_jobs, 100),
            },
        )
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            description = "\n".join(
                str(item.get(key) or "")
                for key in ("description", "basic_qualifications", "preferred_qualifications")
            )
            posted = str(item.get("posted_date") or "")
            posted_at = None
            for fmt in ("%B %d, %Y", "%b %d, %Y"):
                try:
                    posted_at = datetime.strptime(" ".join(posted.split()), fmt).date().isoformat()
                    break
                except ValueError:
                    continue
            path = str(item.get("job_path") or "")
            jobs.append(
                RawJob(
                    external_id=str(item.get("id_icims") or item.get("id") or ""),
                    title=str(item.get("title") or "").strip(),
                    company=str(item.get("company_name") or ctx.source.get("name") or "Amazon"),
                    url=f"https://www.amazon.jobs{path}" if path.startswith("/") else path,
                    location=str(item.get("location") or item.get("city") or ""),
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=posted_at,
                    employment_type=str(item.get("job_schedule_type") or ""),
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)
