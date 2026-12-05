"""RSS 2.0 / Atom / JSON Feed adapter."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from typing import Any, ClassVar

from ...domain.errors import Validation
from ...domain.text import html_to_text
from .base import FetchContext, FetchResult, RawJob


def _text(node: ET.Element, *names: str) -> str:
    for name in names:
        child = node.find(name)
        if child is not None and (child.text or "").strip():
            return (child.text or "").strip()
    return ""


class RSSAdapter:
    adapter_type: ClassVar[str] = "rss"
    supported_modes: ClassVar[frozenset[str]] = frozenset({"rss"})

    def validate_config(self, config: dict[str, Any]) -> None:
        if not str(config.get("feed_url") or "").startswith(("http://", "https://")):
            raise Validation("RSS requires an http(s) config.feed_url")

    def fetch(self, ctx: FetchContext) -> FetchResult:
        feed_url = str(ctx.config("feed_url") or "").strip()
        self.validate_config({"feed_url": feed_url})
        text = ctx.http.get_text(feed_url, max_bytes=3_000_000)
        payload = text.lstrip()
        jobs: list[RawJob] = []
        if payload.startswith("{"):
            data = json.loads(text)
            items = data.get("items") or []
            for item in items[: ctx.max_jobs]:
                title = str(item.get("title") or "")
                url = str(item.get("url") or item.get("external_url") or "")
                if not title or not url:
                    continue
                body = str(item.get("content_html") or item.get("content_text") or item.get("summary") or "")
                jobs.append(
                    RawJob(
                        external_id=str(item.get("id") or url),
                        title=title,
                        company=str(ctx.config("company") or ""),
                        url=url,
                        description_html=body,
                        description_text=html_to_text(body),
                        posted_at=str(item.get("date_published") or "") or None,
                        raw=item,
                    )
                )
            return FetchResult(jobs=jobs)
        root = ET.fromstring(text)
        items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for item in items[: ctx.max_jobs]:
            title = _text(item, "title", "{http://www.w3.org/2005/Atom}title")
            link = _text(item, "link", "{http://www.w3.org/2005/Atom}link")
            if not link:
                link_node = item.find("{http://www.w3.org/2005/Atom}link")
                if link_node is not None:
                    link = link_node.attrib.get("href", "")
            if not title or not link:
                continue
            description = _text(
                item,
                "description",
                "{http://www.w3.org/2005/Atom}summary",
                "{http://www.w3.org/2005/Atom}content",
                "{http://purl.org/rss/1.0/modules/content/}encoded",
            )
            guid = _text(item, "guid", "{http://www.w3.org/2005/Atom}id")
            if bool(ctx.config("job_like_only")) and not any(
                word in f"{title} {description}".lower()
                for word in ("job", "role", "hiring", "engineer", "developer", "manager", "×ž×©×¨×”", "×“×¨×•×©")
            ):
                continue
            jobs.append(
                RawJob(
                    external_id=guid or link,
                    title=title,
                    company=str(ctx.config("company") or ""),
                    url=link,
                    description_html=description,
                    description_text=html_to_text(description),
                    posted_at=_text(item, "pubDate", "{http://www.w3.org/2005/Atom}updated") or None,
                    raw={"title": title, "link": link},
                )
            )
        return FetchResult(jobs=jobs)

