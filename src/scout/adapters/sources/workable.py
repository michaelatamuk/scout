"""Workable public widget API (best effort)."""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


class WorkableAdapter:
    adapter_type: ClassVar[str] = "workable"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("account") or "").strip():
            raise Validation("Workable requires config.account")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        account = str(ctx.config("account") or "").strip()
        self.validate_config({"account": account})
        url = f"https://apply.workable.com/api/v1/widget/accounts/{account}"
        payload = ctx.http.get_json(url, params={"details": "true"})
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            description = str(item.get("description") or "")
            requirements = str(item.get("requirements") or "")
            body = "\n".join(part for part in (description, requirements) if part)
            location = item.get("location") or {}
            location_text = (
                ", ".join(str(location.get(key) or "") for key in ("city", "region", "country") if location.get(key))
                if isinstance(location, dict)
                else str(location)
            )
            jobs.append(
                RawJob(
                    external_id=str(item.get("shortcode") or item.get("id") or ""),
                    title=str(item.get("title") or ""),
                    company=str(ctx.source.get("name") or account),
                    url=str(item.get("url") or item.get("application_url") or ""),
                    apply_url=str(item.get("application_url") or item.get("url") or ""),
                    location=location_text,
                    description_html=body,
                    description_text=html_to_text(body),
                    posted_at=str(item.get("created_at") or "") or None,
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

