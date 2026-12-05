"""Comeet public careers API (credentialed per company)."""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


class ComeetAdapter:
    adapter_type: ClassVar[str] = "comeet"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("company_uid") or "").strip():
            raise Validation("Comeet requires config.company_uid")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        uid = str(ctx.config("company_uid") or "").strip()
        self.validate_config({"company_uid": uid})
        token = ctx.secret(str(ctx.source.get("credential_ref") or "comeet_token")) or str(
            ctx.config("token") or ""
        )
        if not token:
            raise Validation("Comeet requires a company token (credential_ref comeet_token).")
        url = f"https://www.comeet.com/careers-api/2.0/company/{uid}/positions"
        payload = ctx.http.get_json(url, params={"token": token})
        jobs = []
        for item in (payload.get("positions") or [])[: ctx.max_jobs]:
            details = str(item.get("details") or "")
            location = item.get("location") or {}
            location_text = (
                ", ".join(str(location.get(key) or "") for key in ("city", "country") if location.get(key))
                if isinstance(location, dict)
                else str(location)
            )
            jobs.append(
                RawJob(
                    external_id=str(item.get("uid") or item.get("id") or ""),
                    title=str(item.get("name") or item.get("title") or ""),
                    company=str(item.get("company_name") or ctx.source.get("name") or uid),
                    url=str(item.get("url") or item.get("apply_url") or ""),
                    apply_url=str(item.get("apply_url") or item.get("url") or ""),
                    location=location_text,
                    description_html=details,
                    description_text=html_to_text(details),
                    posted_at=str(item.get("created_at") or item.get("updated_at") or "") or None,
                    employment_type=str(item.get("employment_type") or ""),
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

