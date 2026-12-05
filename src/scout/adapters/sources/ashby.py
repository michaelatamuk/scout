"""Ashby public job-board API."""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


class AshbyAdapter:
    adapter_type: ClassVar[str] = "ashby"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("board") or "").strip():
            raise Validation("Ashby requires config.board")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        board = str(ctx.config("board") or "").strip()
        self.validate_config({"board": board})
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
        payload = ctx.http.get_json(url, params={"includeCompensation": "true"})
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            location = str(item.get("location") or "")
            secondary = item.get("secondaryLocations") or []
            if secondary and not location:
                location = ", ".join(str(entry.get("location") or "") for entry in secondary if entry)
            description = str(item.get("descriptionPlain") or "") or html_to_text(str(item.get("descriptionHtml") or ""))
            jobs.append(
                RawJob(
                    external_id=str(item.get("id") or ""),
                    title=str(item.get("title") or ""),
                    company=str(ctx.source.get("name") or board),
                    url=str(item.get("jobUrl") or item.get("applyUrl") or ""),
                    apply_url=str(item.get("applyUrl") or item.get("jobUrl") or ""),
                    location=location,
                    description_html=str(item.get("descriptionHtml") or ""),
                    description_text=description,
                    posted_at=str(item.get("publishedAt") or "") or None,
                    employment_type=str(item.get("employmentType") or ""),
                    remote_hint="remote" if item.get("isRemote") else "",
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

