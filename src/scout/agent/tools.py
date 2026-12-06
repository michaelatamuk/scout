"""Typed tools injected into the openjiuwen ReActAgent."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openjiuwen.core.foundation.tool import LocalFunction, ToolCard

from ..application import applications as app_service
from ..application import approvals as approval_service
from ..application import email as email_service
from ..application import inbox as inbox_service
from ..application import interviews as interview_service
from ..application import learning, matching, tailoring
from ..application import missions as mission_service
from ..application import offers as offer_service
from ..application import research as research_service
from ..application import review as review_service
from ..application import sources as source_service
from ..domain.clock import utc_now
from ..domain.errors import ScoutError
from ..domain.text import truncate
from .context import RunContext

OUTBOUND_TOOLS = {"documents_export", "applications_submit", "email_send"}


def _ok(data: Any, citations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"ok": True, "data": data, "citations": citations or []}


def _err(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, ScoutError):
        return {"ok": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}}
    return {"ok": False, "error": {"code": "tool_error", "message": str(exc)[:500]}}


def _cite(kind: str, entity_id: str, quote: str = "", url: str = "") -> dict[str, Any]:
    return {"type": kind, "id": entity_id, "quote": truncate(quote, 300), "url": url}


def _job_summary(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": job.get("id"),
        "title": job.get("title"),
        "company": job.get("company"),
        "location": job.get("location"),
        "city": job.get("city"),
        "country": job.get("country"),
        "remote_mode": job.get("remote_mode"),
        "salary": {
            "min": job.get("salary_min"),
            "max": job.get("salary_max"),
            "currency": job.get("salary_currency"),
            "period": job.get("salary_period"),
        },
        "url": job.get("url"),
        "status": job.get("status"),
        "inbox_state": job.get("inbox_state", "new"),
        "posted_at": job.get("posted_at"),
    }


def _match_summary(match: dict[str, Any] | None) -> dict[str, Any] | None:
    if not match:
        return None
    return {
        "score": match.get("score"),
        "potential": match.get("potential"),
        "verdict": match.get("verdict"),
        "must_have_pass": bool(match.get("must_have_pass")),
        "summary": match.get("summary"),
        "components": match.get("components", []),
    }


def _make(
    run: RunContext,
    name: str,
    description: str,
    schema: dict[str, Any],
    fn: Callable[..., dict[str, Any]],
    *,
    idempotent: bool = True,
) -> LocalFunction:
    def wrapper(**kwargs: Any) -> dict[str, Any]:
        run.next_tool_call()
        call = run.app.agent.start_tool_call(run.run_id, name, kwargs)
        try:
            result = fn(**kwargs)
            citations = result.get("citations", []) if isinstance(result, dict) else []
            run.app.agent.finish_tool_call(call["id"], status="ok", result=result, citations=citations)
            return result
        except Exception as exc:
            run.app.agent.finish_tool_call(call["id"], status="error", error=str(exc))
            return _err(exc)

    card = ToolCard(
        id=f"scout_{name}_{run.run_id[-8:]}",
        name=name,
        description=description,
        input_params=schema,
        parallel_safe=False,
        idempotent=idempotent,
    )
    return LocalFunction(card=card, func=wrapper)


def build_tools(run: RunContext) -> list[LocalFunction]:
    app = run.app
    tools: list[LocalFunction] = []

    def context_get(**_: Any) -> dict[str, Any]:
        profile = app.profile.get() or {}
        data = {
            "date": utc_now(),
            "profile": {
                "name": profile.get("profile", {}).get("full_name"),
                "headline": profile.get("profile", {}).get("headline"),
                "location": profile.get("profile", {}).get("location"),
                "country": profile.get("profile", {}).get("country"),
            },
            "preferences": profile.get("preferences", {}),
            "constraints": profile.get("constraints", {}),
            "counts": {
                **app.ops.counts(),
                **app.missions.counts(),
                "facts": app.profile.fact_count(),
            },
            "missions": app.missions.list_missions(status="active", limit=10),
            "suggestions": app.missions.suggestions(),
            "active_run": {"id": run.run_id, "kind": run.kind, "mission_id": run.mission_id or None},
        }
        return _ok(data)

    tools.append(
        _make(
            run,
            "context_get",
            "Read the user's profile summary, preferences, constraints, counts, active missions, and suggestions.",
            {"type": "object", "properties": {}},
            context_get,
        )
    )

    def mission_ref(value: Any) -> str:
        text = str(value or "").strip()
        if not text or text.lower() in {"this", "current", "this mission", "the mission"}:
            return run.mission_id
        return text

    def missions(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        if action == "list":
            items = app.missions.list_missions(status=str(kwargs.get("status") or ""), type=str(kwargs.get("type") or ""))
            return _ok(
                [{"id": item["id"], "type": item["type"], "title": item["title"], "status": item["status"], "priority": item["priority"], "steps": item.get("step_counts", {})} for item in items]
            )
        if action == "get":
            mission_id = mission_ref(kwargs.get("mission_id"))
            if not mission_id:
                return {"ok": False, "error": {"code": "validation_error", "message": "mission_id is required"}}
            mission = mission_service.get(app, mission_id)
            return _ok(mission, [_cite("mission", str(mission["id"]), mission.get("goal", ""))])
        if action == "create":
            mission = mission_service.create(
                app,
                type=str(kwargs["mission_type"]),
                title=str(kwargs["title"]),
                goal=str(kwargs["goal"]),
                success_criteria=str(kwargs.get("success_criteria") or ""),
                priority=int(kwargs.get("priority") or 3),
                created_by=str(kwargs.get("created_by") or "agent"),
            )
            if run.mission_id and run.mission_id != mission["id"]:
                app.missions.add_artifact(
                    run.mission_id,
                    kind="child_mission",
                    entity_type="mission",
                    entity_id=str(mission["id"]),
                )
            return _ok(mission, [_cite("mission", str(mission["id"]), mission.get("goal", ""))])
        if action == "create_application":
            job_id = str(kwargs.get("job_id") or "").strip()
            if not job_id:
                found = re.search(r"job_[A-Za-z0-9]+", str(kwargs.get("goal") or ""))
                job_id = found.group(0) if found else ""
            if not job_id:
                return {
                    "ok": False,
                    "error": {
                        "code": "validation_error",
                        "message": "create_application requires job_id (or a job_... id in the goal)",
                    },
                }
            job = app.jobs.get_job(job_id)
            if not job:
                return {"ok": False, "error": {"code": "not_found", "message": "Job not found"}}
            mission = mission_service.create(
                app,
                type="application",
                title=str(kwargs.get("title") or f"Apply to {job.get('title')} at {job.get('company')}"),
                goal=str(
                    kwargs.get("goal")
                    or f"Prepare a grounded CV and cover letter for job {job_id} ({job.get('title')} at {job.get('company')}), request approval, and stop before submission."
                ),
                success_criteria="Documents validated and approved; the human submits on the employer site.",
                priority=2,
                created_by="agent",
            )
            if run.mission_id and run.mission_id != mission["id"]:
                app.missions.add_artifact(
                    run.mission_id,
                    kind="child_mission",
                    entity_type="mission",
                    entity_id=str(mission["id"]),
                )
            return _ok(mission, [_cite("job", str(job["id"]), str(job.get("title") or ""))])
        if action == "update":
            mission_id = mission_ref(kwargs.get("mission_id"))
            if not mission_id:
                return {"ok": False, "error": {"code": "validation_error", "message": "mission_id is required"}}
            fields: dict[str, Any] = {key: kwargs[key] for key in ("status", "priority", "next_review_at") if key in kwargs}
            mission = mission_service.update(app, mission_id, fields)
            return _ok(mission)
        if action == "plan":
            mission_id = mission_ref(kwargs.get("mission_id"))
            if not mission_id:
                return {"ok": False, "error": {"code": "validation_error", "message": "mission_id is required"}}
            mission = mission_service.set_plan(app, mission_id, list(kwargs.get("steps") or []))
            return _ok(mission)
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown missions action: {action}"}}

    tools.append(
        _make(
            run,
            "missions",
            "List, read, create, update, or plan a mission. A mission is a durable career goal with a plan.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "get", "create", "create_application", "update", "plan"]},
                    "mission_id": {"type": "string"},
                    "mission_type": {"type": "string", "enum": sorted(mission_service.MISSION_TYPES)},
                    "title": {"type": "string"},
                    "goal": {"type": "string"},
                    "success_criteria": {"type": "string"},
                    "priority": {"type": "integer", "minimum": 1, "maximum": 5},
                    "status": {"type": "string"},
                    "next_review_at": {"type": "string"},
                    "type": {"type": "string"},
                    "steps": {"type": "array", "items": {"type": "object"}},
                    "created_by": {"type": "string"},
                },
                "required": ["action"],
            },
            missions,
        )
    )

    def jobs_search(**kwargs: Any) -> dict[str, Any]:
        items, total = app.jobs.list_jobs(
            q=str(kwargs.get("query") or ""),
            inbox_state=str(kwargs.get("inbox_state") or ""),
            country=str(kwargs.get("country") or ""),
            remote=str(kwargs.get("remote") or ""),
            limit=min(int(kwargs.get("limit") or 10), 20),
        )
        results = []
        citations = []
        for job in items:
            match = app.matches.latest(str(job["id"]))
            if match is None and app.profile.fact_count() > 0:
                try:
                    match = matching.run_match(app, str(job["id"]))
                except Exception:
                    match = None
            results.append({**_job_summary(job), "match": _match_summary(match)})
            citations.append(_cite("job", str(job["id"]), str(job.get("title") or ""), str(job.get("url") or "")))
        return _ok({"jobs": results, "total": total}, citations)

    tools.append(
        _make(
            run,
            "jobs_search",
            "Search stored jobs with optional query/location/remote/inbox filters and return short match summaries.",
            {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "country": {"type": "string"},
                    "remote": {"type": "string", "enum": ["onsite", "hybrid", "remote", "unknown"]},
                    "inbox_state": {"type": "string", "enum": ["new", "shortlisted", "hidden", "archived"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
            },
            jobs_search,
        )
    )

    def jobs_get(**kwargs: Any) -> dict[str, Any]:
        job = app.jobs.get_job(str(kwargs["job_id"]))
        if job is None:
            return {"ok": False, "error": {"code": "not_found", "message": "Job not found"}}
        job["description_text"] = truncate(str(job.get("description_text") or ""), 6000)
        return _ok(job, [_cite("job", str(job["id"]), str(job.get("title") or ""), str(job.get("url") or ""))])

    tools.append(
        _make(
            run,
            "jobs_get",
            "Read one job with its normalized fields, requirements, sources, user state, and application summary.",
            {"type": "object", "properties": {"job_id": {"type": "string"}}, "required": ["job_id"]},
            jobs_get,
        )
    )

    def match_explain(**kwargs: Any) -> dict[str, Any]:
        job = app.jobs.get_job(str(kwargs["job_id"]))
        if job is None:
            return {"ok": False, "error": {"code": "not_found", "message": "Job not found"}}
        match = matching.run_match(app, str(job["id"]))
        citations = [_cite("job", str(job["id"]), str(job.get("title") or ""), str(job.get("url") or ""))]
        for item in match.get("evidence", []):
            if item.get("fact_id"):
                citations.append(_cite("fact", str(item["fact_id"]), str(item.get("fact_quote") or "")))
            elif item.get("job_quote"):
                citations.append(_cite("job", str(job["id"]), str(item.get("job_quote") or ""), str(job.get("url") or "")))
        return _ok({"job": _job_summary(job), "match": match}, citations)

    tools.append(
        _make(
            run,
            "match_explain",
            "Run the deterministic matcher for a job and return the score, components, evidence, gaps, and risks.",
            {"type": "object", "properties": {"job_id": {"type": "string"}}, "required": ["job_id"]},
            match_explain,
        )
    )

    def match_feedback(**kwargs: Any) -> dict[str, Any]:
        result = matching.feedback(
            app,
            str(kwargs["job_id"]),
            str(kwargs.get("signal") or ""),
            [str(item) for item in (kwargs.get("reasons") or [])],
            str(kwargs.get("note") or ""),
        )
        return _ok(result, [_cite("job", str(kwargs["job_id"]), str(kwargs.get("note") or ""))])

    tools.append(
        _make(
            run,
            "match_feedback",
            "Record whether a match was good or bad, with reasons. Use it to learn from the user's decisions and outcomes.",
            {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string"},
                    "signal": {"type": "string", "enum": ["good", "bad"]},
                    "reasons": {"type": "array", "items": {"type": "string"}},
                    "note": {"type": "string"},
                },
                "required": ["job_id", "signal"],
            },
            match_feedback,
        )
    )

    def inbox(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        if action == "list":
            items = inbox_service.list_inbox(app, limit=int(kwargs.get("limit") or 20))
            return _ok(items, [_cite("email", str(item["id"]), str(item.get("subject") or "")) for item in items])
        if action == "sync":
            return _ok(inbox_service.sync_imap(app, limit=int(kwargs.get("limit") or 20)))
        if action == "mark":
            record = inbox_service.mark(app, str(kwargs["email_id"]), str(kwargs.get("status") or "read"))
            return _ok(record)
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown inbox action: {action}"}}

    tools.append(
        _make(
            run,
            "inbox",
            "Read recent employer email from the local inbox, sync IMAP if configured, or mark a message read/archived.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "sync", "mark"]},
                    "email_id": {"type": "string"},
                    "status": {"type": "string", "enum": ["new", "linked", "read", "archived"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                },
                "required": ["action"],
            },
            inbox,
        )
    )

    def learning_summary(**_: Any) -> dict[str, Any]:
        return _ok(learning.summary(app))

    tools.append(
        _make(
            run,
            "learning",
            "Read feedback and outcome analytics: good/bad signals, reasons, application states, source yield, and document claim health.",
            {"type": "object", "properties": {}},
            learning_summary,
        )
    )

    def company_research(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "build")
        if action == "get":
            return _ok(research_service.get(app, str(kwargs["job_id"])))
        return _ok(research_service.build(app, str(kwargs["job_id"])))

    tools.append(
        _make(
            run,
            "company_research",
            "Build or read a sourced company brief from public APIs (Wikipedia summary, public discussion, job context) with citations.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["build", "get"]},
                    "job_id": {"type": "string"},
                },
                "required": ["action", "job_id"],
            },
            company_research,
        )
    )

    def facts_list(**kwargs: Any) -> dict[str, Any]:
        facts = app.profile.list_facts(include_archived=bool(kwargs.get("include_archived")))
        kind = str(kwargs.get("kind") or "")
        if kind:
            facts = [fact for fact in facts if fact.get("kind") == kind]
        citations = [_cite("fact", str(fact["id"]), str(fact.get("source_quote") or fact.get("detail") or "")) for fact in facts]
        return _ok(facts[:100], citations)

    tools.append(
        _make(
            run,
            "facts_list",
            "List the user's evidence-backed facts (experience, achievements, skills, education, projects, languages).",
            {
                "type": "object",
                "properties": {
                    "kind": {"type": "string"},
                    "include_archived": {"type": "boolean"},
                },
            },
            facts_list,
        )
    )

    def skills(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        root = Path(__file__).resolve().parent / "skills"
        if action == "list":
            items = []
            for path in sorted(root.glob("*/SKILL.md")):
                text = path.read_text(encoding="utf-8")
                description = ""
                for line in text.splitlines():
                    if line.lower().startswith("description:"):
                        description = line.split(":", 1)[1].strip()
                        break
                items.append({"name": path.parent.name, "description": description})
            return _ok(items)
        if action == "read":
            name = str(kwargs.get("name") or "")
            path = (root / name / "SKILL.md").resolve()
            if root.resolve() not in path.parents or not path.is_file():
                return {"ok": False, "error": {"code": "not_found", "message": f"Skill not found: {name}"}}
            return _ok({"name": name, "content": path.read_text(encoding="utf-8")})
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown skills action: {action}"}}

    tools.append(
        _make(
            run,
            "skills",
            "List Scout's career playbooks or read a SKILL.md by name. Use the playbook before a complex career task.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "read"]},
                    "name": {"type": "string"},
                },
                "required": ["action"],
            },
            skills,
        )
    )

    def sources(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "health")
        if action == "list":
            return _ok([source_service.source_view(source) for source in app.jobs.list_sources()])
        if action == "health":
            return _ok(source_service.source_health(app))
        if action == "scan":
            result = source_service.scan_all(app, trigger="agent")
            return _ok(result)
        if action == "search_link":
            source_id = str(kwargs.get("source_id") or "")
            source = app.jobs.get_source(source_id) or app.jobs.get_source_by_slug(source_id)
            if source is None:
                return {"ok": False, "error": {"code": "not_found", "message": f"Source not found: {source_id}"}}
            url = source_service.search_link(
                app,
                str(source["id"]),
                query=str(kwargs.get("query") or ""),
                location=str(kwargs.get("location") or ""),
                remote=str(kwargs.get("remote") or ""),
                language=str(kwargs.get("language") or ""),
            )
            return _ok({"url": url, "note": "Open this search yourself; Scout does not crawl assisted sources."})
        if action == "import_url":
            result = source_service.import_url(
                app,
                str(kwargs["url"]),
                description=str(kwargs.get("description") or ""),
                company=str(kwargs.get("company") or ""),
                title=str(kwargs.get("title") or ""),
            )
            return _ok(result, [_cite("job", str(result["job_id"]), "", str(result.get("url") or ""))])
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown sources action: {action}"}}

    tools.append(
        _make(
            run,
            "sources",
            "Inspect source health, scan fetchable sources, build an assisted search link, or import a pasted job URL. Assisted sources are never crawled.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "health", "scan", "search_link", "import_url"]},
                    "source_id": {"type": "string"},
                    "query": {"type": "string"},
                    "location": {"type": "string"},
                    "remote": {"type": "string"},
                    "language": {"type": "string"},
                    "url": {"type": "string"},
                    "description": {"type": "string"},
                    "company": {"type": "string"},
                    "title": {"type": "string"},
                },
                "required": ["action"],
            },
            sources,
        )
    )

    def documents_compose(**kwargs: Any) -> dict[str, Any]:
        result = tailoring.generate(
            app,
            str(kwargs["job_id"]),
            kinds=[str(kind) for kind in (kwargs.get("kinds") or ["cv", "cover_letter"])],
            base_cv_id=kwargs.get("base_cv_id"),
            tone=str(kwargs.get("tone") or "direct"),
            length=str(kwargs.get("length") or "standard"),
            use_model=bool(kwargs.get("use_model")),
            force=bool(kwargs.get("force")),
        )
        docs = result.get("documents", [])
        citations = [_cite("document", str(doc["id"]), str(doc.get("title") or "")) for doc in docs]
        return _ok(
            {
                "application_id": result.get("application_id"),
                "documents": [
                    {
                        "id": doc.get("id"),
                        "kind": doc.get("kind"),
                        "title": doc.get("title"),
                        "status": doc.get("status"),
                        "claims": [
                            {"id": claim.get("id"), "text": claim.get("text"), "validation": claim.get("validation"), "explanation": claim.get("explanation")}
                            for claim in doc.get("claims", [])
                        ],
                        "diff": doc.get("diff", {}).get("summary"),
                        "warnings": doc.get("warnings", []),
                    }
                    for doc in docs
                ],
            },
            citations,
        )

    tools.append(
        _make(
            run,
            "documents_compose",
            "Compose a grounded CV and/or cover letter for a job from profile facts. Set use_model=true to have the model write the cover letter; claims still validate. Returns claims, validation, and diff summary.",
            {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string"},
                    "kinds": {"type": "array", "items": {"type": "string", "enum": ["cv", "cover_letter"]}},
                    "base_cv_id": {"type": "string"},
                    "tone": {"type": "string", "enum": ["direct", "warm", "formal"]},
                    "length": {"type": "string", "enum": ["short", "standard", "detailed"]},
                    "use_model": {"type": "boolean", "description": "Let the model write the cover letter; claims still validate."},
                    "force": {"type": "boolean", "description": "Regenerate even if a grounded draft already exists."},
                },
                "required": ["job_id"],
            },
            documents_compose,
        )
    )

    def documents_validate(**kwargs: Any) -> dict[str, Any]:
        return _ok(tailoring.validate(app, str(kwargs["document_id"])))

    tools.append(
        _make(
            run,
            "documents_validate",
            "Validate every claim in a generated document against the user's facts.",
            {"type": "object", "properties": {"document_id": {"type": "string"}}, "required": ["document_id"]},
            documents_validate,
        )
    )

    def approvals(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        if action == "list":
            return _ok(app.approvals.list(status=str(kwargs.get("status") or "")))
        if action == "request_export":
            approval = approval_service.request_export_approval(
                app,
                [str(item) for item in (kwargs.get("document_ids") or [])],
                formats=[str(item) for item in (kwargs.get("formats") or ["md", "html"])],
                note=str(kwargs.get("note") or ""),
            )
            return _ok(approval, [_cite("approval", str(approval["id"]), str(approval.get("title") or ""))])
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown approvals action: {action}"}}

    tools.append(
        _make(
            run,
            "approvals",
            "List approvals or request an export approval for exact document versions. Requesting approval does not export.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "request_export"]},
                    "status": {"type": "string"},
                    "document_ids": {"type": "array", "items": {"type": "string"}},
                    "formats": {"type": "array", "items": {"type": "string"}},
                    "note": {"type": "string"},
                },
                "required": ["action"],
            },
            approvals,
        )
    )

    def applications(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        if action == "list":
            return _ok(app_service.list_applications(app, state=str(kwargs.get("state") or "")))
        if action == "get":
            return _ok(app_service.get(app, str(kwargs["application_id"])))
        if action == "create":
            return _ok(app_service.create(app, str(kwargs["job_id"]), str(kwargs.get("state") or "discovered")))
        if action == "transition":
            return _ok(
                app_service.transition(
                    app,
                    str(kwargs["application_id"]),
                    str(kwargs["state"]),
                    note=str(kwargs.get("note") or ""),
                    channel=str(kwargs.get("channel") or ""),
                    confirmation_ref=str(kwargs.get("confirmation_ref") or ""),
                )
            )
        if action == "followup":
            return _ok(
                app_service.add_followup(
                    app,
                    str(kwargs["application_id"]),
                    str(kwargs["due_at"]),
                    kind=str(kwargs.get("kind") or "follow_up"),
                    note=str(kwargs.get("note") or ""),
                )
            )
        if action == "draft_followup":
            return _ok(
                app_service.draft_followup(
                    app,
                    str(kwargs["application_id"]),
                    due_at=str(kwargs.get("due_at") or ""),
                    kind=str(kwargs.get("kind") or "follow_up"),
                )
            )
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown applications action: {action}"}}

    tools.append(
        _make(
            run,
            "applications",
            "List/read/create/transition applications, or schedule a follow-up. State transitions are enforced.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "get", "create", "transition", "followup", "draft_followup"]},
                    "application_id": {"type": "string"},
                    "job_id": {"type": "string"},
                    "state": {"type": "string"},
                    "note": {"type": "string"},
                    "channel": {"type": "string"},
                    "confirmation_ref": {"type": "string"},
                    "due_at": {"type": "string"},
                    "kind": {"type": "string"},
                },
                "required": ["action"],
            },
            applications,
        )
    )

    def offers(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "list")
        if action == "list":
            return _ok(offer_service.list_offers(app, status=str(kwargs.get("status") or "")))
        if action == "get":
            return _ok(offer_service.get(app, str(kwargs["offer_id"])))
        if action == "create":
            fields: dict[str, Any] = {
                key: kwargs[key]
                for key in (
                    "application_id",
                    "job_id",
                    "company",
                    "title",
                    "location",
                    "currency",
                    "base_salary",
                    "bonus",
                    "equity_value",
                    "equity_years",
                    "period",
                    "remote_mode",
                    "commute_minutes",
                    "growth_score",
                    "risk_score",
                    "notes",
                    "decision_by",
                    "fx_rate",
                )
                if key in kwargs and kwargs[key] is not None
            }
            return _ok(offer_service.create(app, fields))
        if action == "update":
            fields = {
                key: kwargs[key]
                for key in ("base_salary", "bonus", "equity_value", "status", "notes", "decision_by", "fx_rate")
                if key in kwargs
            }
            return _ok(offer_service.update(app, str(kwargs["offer_id"]), fields))
        if action == "compare":
            return _ok(offer_service.compare(app, list(kwargs.get("offer_ids") or [])))
        if action == "negotiation":
            return _ok(offer_service.negotiation(app, str(kwargs["offer_id"])))
        if action == "accept":
            return _ok(
                offer_service.accept(
                    app, str(kwargs["offer_id"]), start_date=str(kwargs.get("start_date") or "")
                )
            )
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown offers action: {action}"}}

    tools.append(
        _make(
            run,
            "offers",
            "List, add, update, compare or negotiate offers. Comparison is deterministic; negotiation is a draft, never a send.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["list", "get", "create", "update", "compare", "negotiation", "accept"]},
                    "offer_id": {"type": "string"},
                    "start_date": {"type": "string"},
                    "offer_ids": {"type": "array", "items": {"type": "string"}},
                    "status": {"type": "string"},
                    "application_id": {"type": "string"},
                    "job_id": {"type": "string"},
                    "company": {"type": "string"},
                    "title": {"type": "string"},
                    "location": {"type": "string"},
                    "currency": {"type": "string"},
                    "base_salary": {"type": "number"},
                    "bonus": {"type": "number"},
                    "equity_value": {"type": "number"},
                    "equity_years": {"type": "integer"},
                    "period": {"type": "string", "enum": ["month", "year"]},
                    "remote_mode": {"type": "string", "enum": ["onsite", "hybrid", "remote", "unknown"]},
                    "commute_minutes": {"type": "integer"},
                    "growth_score": {"type": "integer", "minimum": 1, "maximum": 5},
                    "risk_score": {"type": "integer", "minimum": 1, "maximum": 5},
                    "notes": {"type": "string"},
                    "decision_by": {"type": "string"},
                    "fx_rate": {"type": "number", "exclusiveMinimum": 0},
                },
                "required": ["action"],
            },
            offers,
        )
    )

    def interviews_prepare(**kwargs: Any) -> dict[str, Any]:
        result = interview_service.prepare(
            app,
            str(kwargs["interview_id"]),
            use_model=bool(kwargs.get("use_model", True)),
        )
        return _ok(result)

    tools.append(
        _make(
            run,
            "interviews_prepare",
            "Prepare questions, STAR stories, and research prompts for an interview from role requirements and real facts.",
            {
                "type": "object",
                "properties": {
                    "interview_id": {"type": "string"},
                    "use_model": {"type": "boolean", "description": "Use the model to write role-specific questions."},
                },
                "required": ["interview_id"],
            },
            interviews_prepare,
        )
    )

    def interview_study(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "plan")
        if action == "plan":
            return _ok(interview_service.build_study_plan(app, str(kwargs["interview_id"])))
        if action == "update":
            return _ok(
                interview_service.update_study_topic(
                    app,
                    str(kwargs["topic_id"]),
                    status=str(kwargs.get("status") or ""),
                    confidence=kwargs.get("confidence"),
                    note=str(kwargs.get("note") or ""),
                )
            )
        if action == "review":
            return _ok(
                interview_service.review_study_topic(
                    app, str(kwargs["topic_id"]), str(kwargs.get("result") or "good")
                )
            )
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown interview_study action: {action}"}}

    tools.append(
        _make(
            run,
            "interview_study",
            "Build or update a study plan for an interview: topics from requirements and gaps, resources, practice tasks, and confidence.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["plan", "update", "review"]},
                    "interview_id": {"type": "string"},
                    "topic_id": {"type": "string"},
                    "result": {"type": "string", "enum": ["again", "good", "easy"]},
                    "status": {"type": "string", "enum": ["todo", "studying", "confident", "weak"]},
                    "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
                    "note": {"type": "string"},
                },
                "required": ["action"],
            },
            interview_study,
        )
    )

    def interview_debrief(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "save")
        if action == "draft":
            return _ok(interview_service.thank_you_draft(app, str(kwargs["interview_id"])))
        if action == "save":
            return _ok(
                interview_service.debrief(
                    app,
                    str(kwargs["interview_id"]),
                    went_well=str(kwargs.get("went_well") or ""),
                    went_poorly=str(kwargs.get("went_poorly") or ""),
                    questions=kwargs.get("questions") or [],
                    next_step=str(kwargs.get("next_step") or ""),
                )
            )
        return {"ok": False, "error": {"code": "validation_error", "message": f"Unknown interview_debrief action: {action}"}}

    tools.append(
        _make(
            run,
            "interview_debrief",
            "Record how an interview went or draft a thank-you note. Drafts are local; sending is approval-gated.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["save", "draft"]},
                    "interview_id": {"type": "string"},
                    "went_well": {"type": "string"},
                    "went_poorly": {"type": "string"},
                    "questions": {"type": "array", "items": {"type": "string"}},
                    "next_step": {"type": "string"},
                },
                "required": ["action", "interview_id"],
            },
            interview_debrief,
        )
    )

    def weekly_review(**kwargs: Any) -> dict[str, Any]:
        action = str(kwargs.get("action") or "build")
        if action == "get":
            return _ok(review_service.current(app))
        return _ok(review_service.build(app))

    tools.append(
        _make(
            run,
            "weekly_review",
            "Build or read this week's career review: pipeline counts, due follow-ups, interviews, study topics, offers and priorities.",
            {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["build", "get"]},
                },
                "required": ["action"],
            },
            weekly_review,
        )
    )

    def brief_publish(**kwargs: Any) -> dict[str, Any]:
        brief = app.ops.save_brief(
            str(kwargs.get("date") or __import__("datetime").datetime.now(__import__("datetime").UTC).date().isoformat()),
            str(kwargs["content_md"]),
            dict(kwargs.get("data") or {}),
        )
        return _ok(brief, [_cite("brief", str(brief.get("id") or ""), str(kwargs["content_md"])[:300])])

    tools.append(
        _make(
            run,
            "brief_publish",
            "Publish today's daily brief from the agent's plan and evidence.",
            {
                "type": "object",
                "properties": {
                    "content_md": {"type": "string"},
                    "data": {"type": "object"},
                    "date": {"type": "string"},
                },
                "required": ["content_md"],
            },
            brief_publish,
        )
    )

    def mission_step_complete(**kwargs: Any) -> dict[str, Any]:
        step = mission_service.complete_step(
            app,
            str(kwargs["mission_id"]),
            str(kwargs["step_id"]),
            note=str(kwargs.get("note") or ""),
        )
        return _ok(step)

    tools.append(
        _make(
            run,
            "mission_step_complete",
            "Mark a human or agent mission step complete with a note.",
            {
                "type": "object",
                "properties": {"mission_id": {"type": "string"}, "step_id": {"type": "string"}, "note": {"type": "string"}},
                "required": ["mission_id", "step_id"],
            },
            mission_step_complete,
        )
    )

    def email_send(**kwargs: Any) -> dict[str, Any]:
        result = email_service.send(
            app,
            to_address=str(kwargs["to"]),
            subject=str(kwargs["subject"]),
            body=str(kwargs["body"]),
            application_id=str(kwargs.get("application_id") or "") or None,
            kind=str(kwargs.get("kind") or "follow_up"),
        )
        return _ok(result, [_cite("email", str(result.get("id") or ""), str(result.get("subject") or ""))])

    tools.append(
        _make(
            run,
            "email_send",
            "Send or queue an email. This is an outbound tool and is paused for human approval by ConfirmInterruptRail. Without SMTP it writes an .eml to the local outbox.",
            {
                "type": "object",
                "properties": {
                    "to": {"type": "string"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                    "application_id": {"type": "string"},
                    "kind": {"type": "string"},
                },
                "required": ["to", "subject", "body"],
            },
            email_send,
        )
    )

    def documents_export(**kwargs: Any) -> dict[str, Any]:
        return _ok(approval_service.execute(app, str(kwargs["approval_id"]), confirm=True))

    tools.append(
        _make(
            run,
            "documents_export",
            "Execute an approved export. This is an outbound tool and is paused for human approval by ConfirmInterruptRail.",
            {"type": "object", "properties": {"approval_id": {"type": "string"}}, "required": ["approval_id"]},
            documents_export,
            idempotent=True,
        )
    )

    return tools

