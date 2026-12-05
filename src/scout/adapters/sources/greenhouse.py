"""Greenhouse public job-board API."""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


class GreenhouseAdapter:
    adapter_type: ClassVar[str] = "greenhouse"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("board_token") or "").strip():
            raise Validation("Greenhouse requires config.board_token")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        board = str(ctx.config("board_token") or "").strip()
        self.validate_config({"board_token": board})
        url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
        payload = ctx.http.get_json(url, params={"content": "true"})
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            description = item.get("content") or ""
            jobs.append(
                RawJob(
                    external_id=str(item.get("id") or item.get("internal_job_id") or ""),
                    title=str(item.get("title") or ""),
                    company=str(item.get("company_name") or ctx.source.get("name") or board),
                    url=str(item.get("absolute_url") or ""),
                    location=str((item.get("location") or {}).get("name") or ""),
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=str(item.get("updated_at") or "") or None,
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

