"""Manual/pasted URL and job-alert email helpers."""

from __future__ import annotations

import json
import re
from typing import Any, ClassVar

from ...domain.text import html_to_text, normalize_space
from .base import FetchContext, FetchResult, RawJob


def extract_json_ld(html: str) -> dict[str, Any] | None:
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    for block in blocks:
        try:
            data = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        candidates = data if isinstance(data, list) else [data]
        for item in candidates:
            if isinstance(item, dict) and item.get("@type") in {"JobPosting", ["JobPosting"]}:
                return item
            if isinstance(item, dict) and "@graph" in item:
                for node in item["@graph"]:
                    if isinstance(node, dict) and node.get("@type") == "JobPosting":
                        return node
    return None


class ManualAdapter:
    adapter_type: ClassVar[str] = "manual"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"manual"})

    def validate_config(self, config: dict[str, Any]) -> None:
        return None

    def fetch(self, ctx: FetchContext) -> FetchResult:
        raise NotImplementedError("manual import is handled by application.sources.import_url")

    def from_html(self, url: str, html: str, *, source_name: str = "") -> RawJob | None:
        job = extract_json_ld(html)
        if job:
            title = str(job.get("title") or "")
            company = str((job.get("hiringOrganization") or {}).get("name") or source_name or "")
            description = str(job.get("description") or "")
            location = job.get("jobLocation") or {}
            if isinstance(location, list):
                location = location[0] if location else {}
            address = (location.get("address") or {}) if isinstance(location, dict) else {}
            location_text = ", ".join(
                str(address.get(key) or "")
                for key in ("addressLocality", "addressRegion", "addressCountry")
                if address.get(key)
            )
            return RawJob(
                external_id=str(job.get("identifier") or url),
                title=title,
                company=company,
                url=url,
                apply_url=str(job.get("url") or url),
                location=location_text,
                description_html=description,
                description_text=html_to_text(description),
                posted_at=str(job.get("datePosted") or "") or None,
                raw=job,
            )
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.DOTALL | re.IGNORECASE)
        title = normalize_space(title_match.group(1)) if title_match else ""
        body = html_to_text(html)
        if not title and not body:
            return None
        return RawJob(
            external_id=url,
            title=title or "Pasted job",
            company=source_name,
            url=url,
            description_html=html,
            description_text=body[:20_000],
            raw={"url": url, "title": title},
        )


def normalize_email_job(subject: str, body: str, url: str) -> RawJob:
    return RawJob(
        external_id=url or subject,
        title=normalize_space(subject)[:300] or "Email job alert",
        company="",
        url=url,
        description_html=body,
        description_text=html_to_text(body)[:20_000],
        raw={"subject": subject},
    )

