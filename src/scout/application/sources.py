"""Source registry, scanning, normalization, import, and health."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from ..adapters.http import HttpClient
from ..adapters.robots import RobotsCache
from ..adapters.sources.assisted import AssistedAdapter
from ..adapters.sources.base import FetchContext
from ..adapters.sources.manual import ManualAdapter
from ..adapters.sources.registry import get_adapter, validate_source
from ..domain.clock import utc_now
from ..domain.errors import Blocked, NotFound, Validation
from ..domain.matching.extract import extract_requirements
from ..domain.normalize import normalize_job
from ..domain.urls import assert_public_url, display_host
from ..log import get
from .context import Context

log = get("sources")
PACK_DIR = Path(__file__).resolve().parents[1] / "resources" / "packs"


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_packs() -> list[dict[str, Any]]:
    packs: list[dict[str, Any]] = []
    for path in sorted(PACK_DIR.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise Validation(f"Invalid source pack {path.name}: {exc}") from exc
        if isinstance(data, dict):
            packs.append(data)
    return packs


def pack_for(country: str = "", pack_id: str = "") -> dict[str, Any]:
    for pack in load_packs():
        if pack_id and pack.get("id") == pack_id:
            return pack
        if country and country in (pack.get("countries") or []):
            return pack
    return {}


def follow_company(ctx: Context, company: str, http: Any | None = None) -> dict[str, Any]:
    """Find a public Greenhouse or Lever board for a company name.

    LinkedIn is not scraped. This lets the user name the companies they care
    about and move discovery to the company's own public ATS.
    """
    name = " ".join(str(company or "").split()).strip()
    if len(name) < 2:
        raise Validation("Enter a company name.")
    compact = re.sub(r"[^a-z0-9]+", "", name.lower())
    hyphenated = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    tokens = list(dict.fromkeys(token for token in (compact, hyphenated) if token))
    client = http or HttpClient(ctx.settings)
    try:
        for token in tokens:
            try:
                data = client.get_json(
                    f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs",
                    params={"content": "false"},
                )
                jobs = (data or {}).get("jobs") if isinstance(data, dict) else None
                if isinstance(jobs, list):
                    available = len(jobs)
                    if available:
                        return _create_followed_source(
                            ctx,
                            name=name,
                            adapter="greenhouse",
                            token=token,
                            available=available,
                        )
            except Exception:
                pass
            try:
                data = client.get_json(
                    f"https://api.lever.co/v0/postings/{token}",
                    params={"mode": "json"},
                )
                if isinstance(data, list) and data:
                    return _create_followed_source(
                        ctx,
                        name=name,
                        adapter="lever",
                        token=token,
                        available=len(data),
                    )
            except Exception:
                pass
    finally:
        if http is None:
            client.close()
    return {
        "found": False,
        "message": f"No public Greenhouse or Lever board found for {name}. Paste a job URL or add the board manually.",
    }


def _create_followed_source(
    ctx: Context,
    *,
    name: str,
    adapter: str,
    token: str,
    available: int,
) -> dict[str, Any]:
    slug = f"{adapter}-{token}"
    existing = ctx.jobs.get_source_by_slug(slug)
    if existing is not None:
        return {
            "found": True,
            "existing": True,
            "available_jobs": available,
            "source": source_view(existing),
        }
    source = ctx.jobs.create_source(
        {
            "slug": slug,
            "name": name,
            "adapter": adapter,
            "mode": "api",
            "compliance": "allowed",
            "enabled": True,
            "pack": "il",
            "country_codes": ["IL"],
            "config": {"board_token": token} if adapter == "greenhouse" else {"site": token},
            "notes": f"Added from a company name; public {adapter.title()} board.",
            "health": "ok",
        }
    )
    ctx.audit("source.followed", "source", str(source["id"]), f"Followed {name}")
    return {
        "found": True,
        "existing": False,
        "available_jobs": available,
        "source": source_view(source),
    }


def ensure_registry(ctx: Context) -> None:
    for pack in load_packs():
        for source in pack.get("sources") or []:
            if not isinstance(source, dict) or not source.get("slug"):
                continue
            existing = ctx.jobs.get_source_by_slug(str(source["slug"]))
            if existing is not None:
                continue
            try:
                if source.get("enabled"):
                    validate_source(source)
                else:
                    get_adapter(str(source.get("adapter") or ""))
            except Validation as exc:
                log.warning("Skipping invalid seed source %s: %s", source.get("slug"), exc)
                continue
            ctx.jobs.create_source(
                {
                    **source,
                    "pack": pack.get("id", "custom"),
                    "country_codes": source.get("country_codes") or pack.get("countries") or [],
                    "enabled": bool(source.get("enabled")),
                    "health": "assisted" if source.get("mode") == "assisted" else ("manual" if source.get("mode") == "manual" else "ok"),
                }
            )


def list_packs() -> list[dict[str, Any]]:
    result = []
    for pack in load_packs():
        result.append(
            {
                "id": pack.get("id"),
                "name": pack.get("name"),
                "countries": pack.get("countries", []),
                "cities": pack.get("cities", []),
                "languages": pack.get("languages", []),
                "currency": pack.get("currency"),
                "notes": pack.get("notes", []),
                "source_count": len(pack.get("sources") or []),
            }
        )
    return result


def source_view(source: dict[str, Any]) -> dict[str, Any]:
    config = source.get("config") or {}
    view = dict(source)
    view["search_url_template"] = config.get("search_url_template", "")
    view["fetchable"] = source.get("mode") in {"api", "rss"}
    view["auto_fetch"] = view["fetchable"] and bool(source.get("enabled"))
    view["manual_fetch_allowed"] = bool(config.get("allow_manual_fetch", True))
    view["credential_configured"] = None
    return view


def search_link(ctx: Context, source_id: str, *, query: str, location: str = "", remote: str = "", language: str = "") -> str:
    source = ctx.jobs.get_source(source_id)
    if source is None:
        raise NotFound("Source")
    if source.get("adapter") != "assisted":
        raise Validation("Only assisted sources build search links.")
    return AssistedAdapter().search_url(source, query=query, location=location, remote=remote, language=language)


def _context_for(ctx: Context, source: dict[str, Any], http: HttpClient | None = None) -> FetchContext:
    client = http or HttpClient(ctx.settings)
    pack = pack_for(country=(source.get("country_codes") or [""])[0], pack_id=source.get("pack", ""))
    return FetchContext(
        source=source,
        http=client,
        robots=RobotsCache(client),
        secrets=ctx.secret_value,
        now=__import__("datetime").datetime.now(__import__("datetime").UTC),
        pack=pack,
        max_jobs=_int((source.get("config") or {}).get("max_jobs"), ctx.settings.max_jobs_per_source),
    )


def scan_source(
    ctx: Context,
    source_id: str,
    *,
    trigger: str = "manual",
    catch_up: bool = False,
    http: HttpClient | None = None,
) -> dict[str, Any]:
    source = ctx.jobs.get_source(source_id)
    if source is None:
        raise NotFound("Source")
    if source.get("mode") in {"assisted", "manual"}:
        raise Validation(
            "This source is user-assisted and is never scanned automatically.",
            search_url_template=(source.get("config") or {}).get("search_url_template", ""),
        )
    if not source.get("enabled") and trigger != "test":
        raise Validation("Enable the source before scanning it.")
    run_id = ctx.jobs.create_source_run(source_id, trigger, catch_up)
    fetched = normalized = inserted = updated = duplicates = 0
    errors: list[str] = []
    client = http or HttpClient(ctx.settings)
    try:
        adapter = get_adapter(str(source["adapter"]))
        result = adapter.fetch(_context_for(ctx, source, client))
        fetched = len(result.jobs)
        if result.partial:
            errors.extend(result.errors)
        for raw in result.jobs:
            try:
                job = normalize_job(raw, source, pack_for(country=(source.get("country_codes") or [""])[0], pack_id=source.get("pack", "")))
                normalized += 1
                job_id, was_inserted, was_duplicate = ctx.jobs.upsert_job(job, source, raw.raw)
                if was_inserted:
                    inserted += 1
                else:
                    updated += 1
                if was_duplicate:
                    duplicates += 1
                existing_reqs = ctx.jobs.list_requirements(job_id)
                if not existing_reqs:
                    profile_skills = [str(fact.get("title") or "") for fact in ctx.profile.list_facts() if fact.get("kind") == "skill"]
                    reqs = extract_requirements(str(job.get("description_text") or ""), profile_skills)
                    ctx.jobs.replace_requirements(job_id, reqs)
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {str(exc)[:200]}")
        status = "partial" if errors else "ok"
        ctx.jobs.finish_source_run(
            run_id,
            status,
            fetched=fetched,
            normalized=normalized,
            inserted=inserted,
            updated=updated,
            duplicates=duplicates,
            errors=errors,
        )
        now = utc_now()
        health = "degraded" if errors else "ok"
        ctx.jobs.update_source(
            source_id,
            {
                "last_run_at": now,
                "last_success_at": now if not errors else source.get("last_success_at"),
                "health": health,
                "consecutive_failures": 0 if not errors else int(source.get("consecutive_failures", 0)) + 1,
            },
            user_modified=False,
        )
        ctx.audit(
            "source.scanned",
            "source",
            source_id,
            f"Scanned {source.get('name')}: {inserted} new, {updated} updated",
            {"run_id": run_id, "errors": errors[:10]},
        )
        return {
            "run_id": run_id,
            "status": status,
            "fetched": fetched,
            "normalized": normalized,
            "inserted": inserted,
            "updated": updated,
            "duplicates": duplicates,
            "errors": errors,
        }
    except Exception as exc:
        message = str(exc)
        ctx.jobs.finish_source_run(run_id, "failed", fetched=fetched, normalized=normalized, errors=[message])
        health = "needs_credential" if "credential" in message.lower() or "401" in message else "degraded"
        ctx.jobs.update_source(
            source_id,
            {
                "last_run_at": utc_now(),
                "health": health,
                "consecutive_failures": int(source.get("consecutive_failures", 0)) + 1,
            },
            user_modified=False,
        )
        ctx.audit("source.scan_failed", "source", source_id, f"Scan failed: {message[:200]}")
        raise
    finally:
        if http is None:
            client.close()


def scan_all(
    ctx: Context, *, trigger: str = "manual", catch_up: bool = False, http: HttpClient | None = None
) -> dict[str, Any]:
    results = []
    errors = []
    for source in ctx.jobs.list_sources():
        if not source.get("enabled") or source.get("mode") not in {"api", "rss"}:
            continue
        try:
            results.append(scan_source(ctx, str(source["id"]), trigger=trigger, catch_up=catch_up, http=http))
        except Exception as exc:
            errors.append({"source": source.get("slug"), "error": str(exc)[:300]})
    return {"scanned": len(results), "results": results, "errors": errors}


def source_health(ctx: Context) -> list[dict[str, Any]]:
    items = []
    for source in ctx.jobs.list_sources():
        items.append(
            {
                "id": source.get("id"),
                "slug": source.get("slug"),
                "name": source.get("name"),
                "mode": source.get("mode"),
                "health": source.get("health"),
                "enabled": source.get("enabled"),
                "last_run_at": source.get("last_run_at"),
                "last_success_at": source.get("last_success_at"),
                "consecutive_failures": source.get("consecutive_failures"),
                "note": source.get("notes", ""),
            }
        )
    return items


def _match_source_by_host(ctx: Context, url: str) -> dict[str, Any] | None:
    host = display_host(url).lower()
    for source in ctx.jobs.list_sources():
        config = source.get("config") or {}
        template = str(config.get("search_url_template") or source.get("base_url") or "")
        template_host = display_host(template).lower() if template else ""
        if template_host and (host == template_host or host.endswith("." + template_host)):
            return source
    return None


def import_url(
    ctx: Context,
    url: str,
    *,
    description: str = "",
    company: str = "",
    title: str = "",
    html: str = "",
    http: HttpClient | None = None,
) -> dict[str, Any]:
    """Import a user-pasted job URL. Restricted hosts are never fetched."""

    parsed = assert_public_url(url, resolve=not bool(html))
    source = _match_source_by_host(ctx, parsed)
    config = (source or {}).get("config") or {}
    allow_fetch = bool(config.get("allow_manual_fetch", True))
    if source and not allow_fetch and not description:
        raise Validation(
            "This source is user-assisted and cannot be fetched. Paste the job description text instead.",
            source=source.get("slug"),
        )
    if source is None:
        # Use the manual source record for provenance, creating it if needed.
        source = ctx.jobs.get_source_by_slug("manual")
        if source is None:
            source = ctx.jobs.create_source(
                {
                    "slug": "manual",
                    "name": "Manual / pasted link",
                    "adapter": "manual",
                    "pack": "custom",
                    "mode": "manual",
                    "compliance": "manual",
                    "enabled": True,
                    "config": {"allow_manual_fetch": True},
                }
            )
    raw = None
    client = http or HttpClient(ctx.settings)
    try:
        if description:
            from ..adapters.sources.base import RawJob

            raw = RawJob(
                external_id=parsed,
                title=title or "Pasted job",
                company=company or source.get("name", ""),
                url=parsed,
                description_html=description,
                description_text=description,
                raw={"url": parsed, "manual": True},
            )
        elif allow_fetch:
            assert_public_url(parsed)
            robots = RobotsCache(client)
            if not robots.can_fetch(parsed, fail_closed=True):
                raise Blocked("robots.txt disallows fetching this URL; paste the description instead.", url=parsed)
            if not html:
                html = client.get_text(parsed, max_bytes=3_000_000)
            raw = ManualAdapter().from_html(parsed, html, source_name=str(company or source.get("name") or ""))
        if raw is None:
            raise Validation("Could not extract a job from this URL; paste the description.")
        job = normalize_job(raw, source, pack_for(country=(source.get("country_codes") or [""])[0]))
        if company:
            job["company"] = company
        if title:
            job["title"] = title
        job_id, inserted, _ = ctx.jobs.upsert_job(job, source, raw.raw)
        if not ctx.jobs.list_requirements(job_id):
            profile_skills = [str(fact.get("title") or "") for fact in ctx.profile.list_facts() if fact.get("kind") == "skill"]
            ctx.jobs.replace_requirements(job_id, extract_requirements(str(job.get("description_text") or ""), profile_skills))
        ctx.audit("job.imported", "job", job_id, f"Imported {job.get('title')} from {display_host(parsed)}")
        return {"job_id": job_id, "inserted": inserted, "url": parsed, "manual_fetch": allow_fetch}
    finally:
        if http is None:
            client.close()
