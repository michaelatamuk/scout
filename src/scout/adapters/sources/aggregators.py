"""Adzuna, Jooble, Careerjet: credentialed aggregator adapters."""

from __future__ import annotations

from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


def _money(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class AdzunaAdapter:
    adapter_type: ClassVar[str] = "adzuna"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("country") or "").strip():
            raise Validation("Adzuna requires config.country")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        self.validate_config(ctx.source.get("config") or {})
        app_id = str(ctx.config("app_id") or "") or ctx.secret("adzuna_app_id")
        app_key = ctx.secret(str(ctx.source.get("credential_ref") or "adzuna_app_key")) or str(ctx.config("app_key") or "")
        if not app_id or not app_key:
            raise Validation("Adzuna requires app_id and app_key credentials.")
        country = str(ctx.config("country") or "gb")
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        payload = ctx.http.get_json(
            url,
            params={
                "app_id": app_id,
                "app_key": app_key,
                "results_per_page": min(ctx.max_jobs, 50),
                "what": ctx.config("what", ""),
                "where": ctx.config("where", ""),
                "content-type": "application/json",
            },
        )
        jobs = []
        for item in (payload.get("results") or [])[: ctx.max_jobs]:
            description = str(item.get("description") or "")
            jobs.append(
                RawJob(
                    external_id=str(item.get("id") or item.get("redirect_url") or ""),
                    title=str(item.get("title") or ""),
                    company=str((item.get("company") or {}).get("display_name") or ""),
                    url=str(item.get("redirect_url") or ""),
                    location=str((item.get("location") or {}).get("display_name") or ""),
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=str(item.get("created") or "") or None,
                    salary_min=_money(item.get("salary_min")),
                    salary_max=_money(item.get("salary_max")),
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)


class JoobleAdapter:
    adapter_type: ClassVar[str] = "jooble"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        return None

    def fetch(self, ctx: FetchContext) -> FetchResult:
        key = ctx.secret(str(ctx.source.get("credential_ref") or "jooble_api_key")) or str(
            ctx.config("api_key") or ""
        )
        if not key:
            raise Validation("Jooble requires an API key.")
        url = f"https://jooble.org/api/{key}"
        response = ctx.http._client.post(
            url,
            json={"keywords": ctx.config("keywords", ""), "location": ctx.config("location", "")},
        )
        response.raise_for_status()
        payload = response.json()
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            description = str(item.get("snippet") or "")
            jobs.append(
                RawJob(
                    external_id=str(item.get("id") or item.get("link") or ""),
                    title=str(item.get("title") or ""),
                    company=str(item.get("company") or ""),
                    url=str(item.get("link") or ""),
                    location=str(item.get("location") or ""),
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=str(item.get("updated") or "") or None,
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)


class CareerjetAdapter:
    adapter_type: ClassVar[str] = "careerjet"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"api"})

    def validate_config(self, config: dict[str, Any]) -> None:
        return None

    def fetch(self, ctx: FetchContext) -> FetchResult:
        affid = ctx.secret(str(ctx.source.get("credential_ref") or "careerjet_affid")) or str(
            ctx.config("affid") or ""
        )
        if not affid:
            raise Validation("Careerjet requires an affiliate id.")
        payload = ctx.http.get_json(
            "https://public.api.careerjet.net/search",
            params={
                "locale_code": ctx.config("locale", "en_GB"),
                "keywords": ctx.config("keywords", ""),
                "location": ctx.config("location", ""),
                "affid": affid,
                "pagesize": min(ctx.max_jobs, 100),
            },
        )
        jobs = []
        for item in (payload.get("jobs") or [])[: ctx.max_jobs]:
            description = str(item.get("description") or "")
            jobs.append(
                RawJob(
                    external_id=str(item.get("url") or ""),
                    title=str(item.get("title") or ""),
                    company=str(item.get("company") or ""),
                    url=str(item.get("url") or ""),
                    location=str(item.get("locations") or ""),
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=str(item.get("date") or "") or None,
                    salary_min=_money(item.get("salary_min")),
                    salary_max=_money(item.get("salary_max")),
                    salary_currency=str(item.get("salary_currency_code") or ""),
                    raw=item,
                )
            )
        return FetchResult(jobs=jobs)

