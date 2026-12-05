"""Lever public postings API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


def _iso(value: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=UTC).replace(microsecond=0).isoformat()
    except (TypeError, ValueError, OSError):
        return None


class LeverAdapter:
    adapter_type: ClassVar[str] = "lever"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("site") or "").strip():
            raise Validation("Lever requires config.site")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        site = str(ctx.config("site") or "").strip()
        self.validate_config({"site": site})
        url = f"https://api.lever.co/v0/postings/{site}"
        payload = ctx.http.get_json(url, params={"mode": "json"})
        jobs = []
        for item in (payload or [])[: ctx.max_jobs]:
            categories = item.get("categories") or {}
            description = item.get("descriptionPlain") or html_to_text(item.get("description") or "")
            jobs.append(
                RawJob(
                    external_id=str(item.get("id") or ""),
                    title=str(item.get("text") or ""),
                    company=str(ctx.source.get("name") or site),
                    url=str(item.get("hostedUrl") or ""),
                    apply_url=str(item.get("applyUrl") or item.get("hostedUrl") or ""),
                    location=str(categories.get("location") or ""),
                    description_html=str(item.get("description") or ""),
                    description_text=description,
                    posted_at=_iso(item.get("createdAt")),
                    employment_type=str(categories.get("commitment") or ""),
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

