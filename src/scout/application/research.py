"""Company research from public APIs, with source citations."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..adapters.http import HttpClient
from ..domain.errors import NotFound
from .context import Context


def build(ctx: Context, job_id: str, *, http: Any | None = None) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    company = str(job.get("company") or "").strip()
    if not company:
        raise NotFound("Company")
    client = http or HttpClient(ctx.settings)
    sources: list[dict[str, str]] = []
    sections: list[str] = [f"# {company}"]
    snapshot = ""
    try:
        slug = quote(company.replace(" ", "_"))
        data = client.get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}")
        snapshot = str((data or {}).get("extract") or "").strip()
        if snapshot:
            page = str((data or {}).get("content_urls", {}).get("desktop", {}).get("page") or f"https://en.wikipedia.org/wiki/{slug}")
            sources.append({"title": f"Wikipedia: {company}", "url": page, "kind": "encyclopedia"})
    except Exception:
        snapshot = ""
    if snapshot:
        sections.extend(["", "## Snapshot", snapshot])

    discussions: list[dict[str, str]] = []
    try:
        data = client.get_json(
            "https://hn.algolia.com/api/v1/search",
            params={"query": company, "tags": "story", "hitsPerPage": 5},
        )
        for hit in (data or {}).get("hits") or []:
            title = str(hit.get("title") or "").strip()
            url = str(hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID') or ''}")
            if title:
                discussions.append(
                    {
                        "title": title,
                        "url": url,
                        "created_at": str(hit.get("created_at") or "")[:10],
                    }
                )
                sources.append({"title": title, "url": url, "kind": "discussion"})
    except Exception:
        discussions = []
    if discussions:
        sections.extend(["", "## Recent public discussion"])
        for item in discussions:
            sections.append(f"- [{item['title']}]({item['url']}){' — ' + item['created_at'] if item['created_at'] else ''}")

    requirements = ctx.jobs.list_requirements(job_id)
    skills = [str(item.get("skill") or "").replace("_", " ") for item in requirements if item.get("skill")][:4]
    sections.extend(
        [
            "",
            "## Job context",
            f"- Role: {job.get('title') or ''}",
            f"- Location: {job.get('location') or 'not stated'}",
            f"- Source: {job.get('url') or 'not recorded'}",
            "",
            "## Interview angles",
        ]
    )
    if skills:
        for skill in skills:
            sections.append(f"- How does the team use {skill} in this role, and what does good look like in the first 90 days?")
    else:
        sections.append("- What does success look like in the first 90 days?")
    sections.extend(["", "## Sources"])
    if sources:
        for index, source in enumerate(sources, 1):
            sections.append(f"{index}. [{source['title']}]({source['url']})")
    else:
        sections.append("No public sources were reachable. Scout will not invent company facts.")
    content = "\n".join(sections).strip() + "\n"
    research = ctx.interviews.put_research(job_id, company, content, sources)
    ctx.audit("research.built", "job", job_id, f"Built company research for {company}")
    return research


def get(ctx: Context, job_id: str) -> dict[str, Any]:
    return ctx.interviews.get_research(job_id) or {}
