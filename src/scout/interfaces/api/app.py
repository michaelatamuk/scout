"""FastAPI application: resource API, mission/agent API, and local SPA serving."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import secrets
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ... import __version__
from ...agent.service import AgentService
from ...application import applications as application_service
from ...application import approvals as approval_service
from ...application import email as email_service
from ...application import inbox as inbox_service
from ...application import interviews as interview_service
from ...application import learning, matching, tailoring
from ...application import missions as mission_service
from ...application import offers as offer_service
from ...application import onboarding as onboarding_service
from ...application import profile as profile_service
from ...application import research as research_service
from ...application import review as review_service
from ...application import sources as source_service
from ...application.context import open_context
from ...config import Settings, load_settings
from ...domain.clock import utc_now
from ...domain.errors import ScoutError
from ...domain.matching.relevance import is_relevant_job
from ...store.migrate import migration_status

DIST = Path(__file__).resolve().parent / "static" / "dist"


class AgentRunRequest(BaseModel):
    kind: str = "chat"
    goal: str
    mission_id: str = ""


class InterruptResolve(BaseModel):
    interrupt_id: str
    response: dict[str, Any]


class MissionCreate(BaseModel):
    type: str
    title: str
    goal: str
    success_criteria: str = ""
    priority: int = 3
    start: bool = False


class MissionPatch(BaseModel):
    status: str | None = None
    priority: int | None = None
    next_review_at: str | None = None
    title: str | None = None
    goal: str | None = None


class Approve(BaseModel):
    note: str = ""


class Decision(BaseModel):
    decision: str
    note: str = ""


class ApplicationCreate(BaseModel):
    job_id: str
    state: str = "discovered"


class Transition(BaseModel):
    state: str
    note: str = ""
    channel: str = ""
    confirmation_ref: str = ""


class FollowupCreate(BaseModel):
    due_at: str
    kind: str = "follow_up"
    note: str = ""


class InterviewCreate(BaseModel):
    application_id: str | None = None
    job_id: str | None = None
    stage: str = "screen"
    scheduled_at: str | None = None
    duration_minutes: int = 45
    format: str = "video"
    location: str = ""
    notes: str = ""


class ImportJob(BaseModel):
    url: str
    description: str = ""
    company: str = ""
    title: str = ""


class SearchLink(BaseModel):
    query: str = ""
    location: str = ""
    remote: str = ""
    language: str = ""


class FollowCompany(BaseModel):
    company: str


class SecretValue(BaseModel):
    value: str


class Proposals(BaseModel):
    proposals: list[dict[str, Any]]


class FactPatch(BaseModel):
    fields: dict[str, Any]


class Feedback(BaseModel):
    signal: str
    reasons: list[str] = []
    note: str = ""


class OnboardingComplete(BaseModel):
    identity: dict[str, Any] = {}
    preferences: dict[str, Any] = {}
    constraints: dict[str, Any] = {}
    proposals: list[dict[str, Any]] = []
    create_mission: bool = True
    start: bool = True
    mission_type: str = "market_scan"
    title: str = ""
    goal: str = ""


def _valid_basic_auth(header: str, settings: Settings) -> bool:
    if not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header[6:], validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return False
    username, separator, password = raw.partition(":")
    return bool(separator) and secrets.compare_digest(
        username, settings.access_user
    ) and secrets.compare_digest(password, settings.access_password)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    ctx = open_context(settings=cfg)
    agents = AgentService(ctx)
    app = FastAPI(title="Scout", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.ctx = ctx
    app.state.agents = agents

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if cfg.access_protected:
            if cfg.access_token:
                provided = request.query_params.get("access", "")
                if provided:
                    if secrets.compare_digest(provided, cfg.access_token):
                        response = RedirectResponse(url=request.url.path or "/", status_code=303)
                        response.set_cookie(
                            "scout_access",
                            cfg.access_token,
                            max_age=30 * 24 * 3600,
                            httponly=True,
                            secure=request.url.scheme == "https",
                            samesite="lax",
                        )
                        return response
                    return JSONResponse(
                        {"error": {"code": "unauthorized", "message": "Invalid access token"}},
                        status_code=401,
                    )
                cookie = request.cookies.get("scout_access", "")
                if not cookie or not secrets.compare_digest(cookie, cfg.access_token):
                    if not _valid_basic_auth(request.headers.get("authorization", ""), cfg):
                        return JSONResponse(
                            {"error": {"code": "unauthorized", "message": "Scout access password required"}},
                            status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="Scout"'},
                        )
            elif not _valid_basic_auth(request.headers.get("authorization", ""), cfg):
                return JSONResponse(
                    {"error": {"code": "unauthorized", "message": "Scout access password required"}},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="Scout"'},
                )
        if path.startswith("/api"):
            host = (request.headers.get("host") or "").split(":")[0].lower()
            allowed = set(cfg.allowed_hosts) | {"testserver", "127.0.0.1", "localhost"}
            host_ok = host in allowed or (
                cfg.access_protected and host.endswith(".trycloudflare.com")
            )
            if host and not host_ok:
                return JSONResponse({"error": {"code": "forbidden", "message": "Host is not allowed"}}, status_code=403)
            if cfg.api_token and path not in {"/api/health", "/api/ready"}:
                auth = request.headers.get("authorization", "")
                if auth != f"Bearer {cfg.api_token}":
                    return JSONResponse({"error": {"code": "unauthorized", "message": "Authentication required"}}, status_code=401)
            if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not request.headers.get("authorization"):
                if request.headers.get("x-scout-client") != "web":
                    return JSONResponse(
                        {"error": {"code": "forbidden", "message": "Missing X-Scout-Client header"}},
                        status_code=403,
                    )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    @app.exception_handler(ScoutError)
    async def scout_error(_: Request, exc: ScoutError):
        return JSONResponse(
            {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
            status_code=exc.status,
        )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "version": __version__,
            "schema_version": migration_status(ctx.db)["current"],
            "database": {"dialect": ctx.db.dialect, "ok": True},
            "worker": worker_status(),
            "ai": {"provider": cfg.ai_provider, "model": cfg.ai_model or "deepseek-v4-flash"},
            "counts": {**ctx.ops.counts(), **ctx.missions.counts(), "facts": ctx.profile.fact_count()},
            "coverage": agents.coverage(),
        }

    @app.get("/api/ready")
    def ready() -> dict[str, Any]:
        return {"ok": True, "dist": DIST.is_dir(), "schema": migration_status(ctx.db)}

    @app.get("/api/worker/status")
    def worker_status() -> dict[str, Any]:
        lease = ctx.ops.lease_status()
        return {"lease": lease, "runs": ctx.ops.list_runs(limit=10)}

    @app.get("/api/today")
    def today() -> dict[str, Any]:
        return {**agents.today(), "worker": worker_status()}

    @app.get("/api/onboarding")
    def onboarding_status() -> dict[str, Any]:
        return onboarding_service.status(ctx)

    @app.post("/api/onboarding/import")
    async def onboarding_import(
        file: UploadFile | None = File(default=None),
        text: str = Form(default=""),
    ) -> dict[str, Any]:
        if file is not None:
            payload = await file.read()
            return profile_service.import_cv(ctx, filename=file.filename or "profile", payload=payload)
        if text.strip():
            return profile_service.import_text(ctx, text=text, title="Onboarding import")
        raise HTTPException(400, "Provide a file or pasted profile text")

    @app.post("/api/onboarding/complete")
    def onboarding_complete(body: OnboardingComplete) -> dict[str, Any]:
        result = onboarding_service.complete(ctx, body.model_dump())
        mission = result.get("mission")
        if body.start and mission and ctx.secret_meta("llm_api_key").get("configured"):
            result["run"] = agents.mission_step(str(mission["id"]))
        return result

    @app.post("/api/onboarding/skip")
    def onboarding_skip() -> dict[str, Any]:
        return onboarding_service.skip(ctx)

    @app.get("/api/agent/coverage")
    def coverage() -> dict[str, Any]:
        return agents.coverage()

    @app.get("/api/missions")
    def missions(status: str = "", type: str = "") -> dict[str, Any]:
        return {"items": mission_service.list_missions(ctx, status=status, type=type)}

    @app.post("/api/missions")
    def create_mission(body: MissionCreate) -> dict[str, Any]:
        mission = mission_service.create(
            ctx,
            type=body.type,
            title=body.title,
            goal=body.goal,
            success_criteria=body.success_criteria,
            priority=body.priority,
            created_by=ctx.actor,
        )
        if body.start:
            run = agents.mission_step(str(mission["id"]))
            return {"mission": mission, "run": run}
        return mission

    @app.get("/api/missions/{mission_id}")
    def get_mission(mission_id: str) -> dict[str, Any]:
        return mission_service.get(ctx, mission_id)

    @app.patch("/api/missions/{mission_id}")
    def patch_mission(mission_id: str, body: MissionPatch) -> dict[str, Any]:
        fields = {key: value for key, value in body.model_dump().items() if value is not None}
        return mission_service.update(ctx, mission_id, fields)

    @app.post("/api/missions/{mission_id}/run")
    def run_mission(mission_id: str, step_id: str | None = None) -> dict[str, Any]:
        run = agents.mission_step(mission_id, step_id)
        return run

    @app.post("/api/missions/{mission_id}/steps/{step_id}/complete")
    def complete_step(mission_id: str, step_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return mission_service.complete_step(ctx, mission_id, step_id, str(body.get("note") or ""))

    @app.post("/api/agent/runs")
    def create_run(body: AgentRunRequest) -> dict[str, Any]:
        run = agents.create_run(kind=body.kind, goal=body.goal, mission_id=body.mission_id)
        agents.start(str(run["id"]))
        return {"run": run, "stream_url": f"/api/agent/runs/{run['id']}/stream"}

    @app.post("/api/agent/chat")
    def chat(body: AgentRunRequest) -> dict[str, Any]:
        run = agents.create_run(kind="chat", goal=body.goal, mission_id=body.mission_id)
        agents.start(str(run["id"]))
        return {"run": run, "stream_url": f"/api/agent/runs/{run['id']}/stream"}

    @app.get("/api/agent/runs")
    def list_runs(kind: str = "", status: str = "", limit: int = 50) -> dict[str, Any]:
        return {"items": ctx.agent.list_runs(kind=kind, status=status, limit=limit)}

    @app.get("/api/agent/runs/{run_id}")
    def get_run(run_id: str) -> dict[str, Any]:
        return ctx.agent.detail(run_id)

    @app.post("/api/agent/runs/{run_id}/cancel")
    def cancel_run(run_id: str) -> dict[str, Any]:
        agents.runtime.cancel(run_id)
        return ctx.agent.get_run(run_id) or {}

    @app.post("/api/agent/runs/{run_id}/resume")
    def resume_run(run_id: str, body: InterruptResolve) -> dict[str, Any]:
        run = agents.resume(run_id, body.interrupt_id, body.response)
        return run

    @app.get("/api/agent/runs/{run_id}/stream")
    async def stream_run(run_id: str) -> StreamingResponse:
        async def events():
            last_tools = 0
            last_status = ""
            for _ in range(600):
                detail = ctx.agent.detail(run_id)
                run = detail.get("run") or {}
                status = str(run.get("status") or "")
                tools = detail.get("tool_calls") or []
                if len(tools) > last_tools:
                    for tool in tools[last_tools:]:
                        yield _sse("tool.finished", {"tool_call_id": tool.get("id"), "tool": tool.get("tool_name"), "status": tool.get("status"), "summary": str(tool.get("result") or "")[:300]})
                    last_tools = len(tools)
                if status != last_status:
                    yield _sse("run.status", {"run_id": run_id, "status": status})
                    last_status = status
                if status in {"succeeded", "failed", "waiting", "cancelled", "budget_exceeded"}:
                    yield _sse("run.finished", {"run_id": run_id, "status": status, "run": run})
                    break
                await asyncio.sleep(0.5)
        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/api/approvals")
    def list_approvals(status: str = "", kind: str = "") -> dict[str, Any]:
        return {"items": ctx.approvals.list(status=status, kind=kind)}

    @app.get("/api/approvals/{approval_id}")
    def get_approval(approval_id: str) -> dict[str, Any]:
        approval = ctx.approvals.get(approval_id)
        if approval is None:
            raise HTTPException(404, "Approval not found")
        return approval

    @app.post("/api/approvals/{approval_id}/decide")
    def decide(approval_id: str, body: Decision) -> dict[str, Any]:
        return approval_service.decide(ctx, approval_id, body.decision, body.note)

    @app.post("/api/approvals/{approval_id}/execute")
    def execute(approval_id: str) -> dict[str, Any]:
        return approval_service.execute(ctx, approval_id, confirm=True)

    @app.post("/api/approvals/{approval_id}/cancel")
    def cancel_approval(approval_id: str, body: Approve = Body(default=Approve())) -> dict[str, Any]:
        return approval_service.cancel(ctx, approval_id, body.note)

    @app.get("/api/jobs")
    def list_jobs(
        q: str = "",
        inbox_state: str = "",
        country: str = "",
        remote: str = "",
        scope: str = "relevant",
        limit: int = 50,
    ) -> dict[str, Any]:
        fetch_limit = 500 if scope == "relevant" else min(limit, 200)
        items, total = ctx.jobs.list_jobs(
            q=q,
            inbox_state=inbox_state,
            country=country,
            remote=remote,
            limit=fetch_limit,
        )
        profile = ctx.profile.get() or {}
        preferences = profile.get("preferences", {})
        candidates = []
        for job in items:
            payload = _job_api(job)
            if scope == "relevant" and not is_relevant_job(payload, preferences):
                continue
            candidates.append((job, payload))
        result = []
        for job, payload in candidates:
            match = ctx.matches.latest(str(job["id"]))
            origin = ctx.db.query_one(
                "SELECT s.name, s.mode FROM job_origins o JOIN job_sources s ON s.id = o.source_id "
                "WHERE o.job_id = ? ORDER BY o.last_seen_at DESC LIMIT 1",
                (job["id"],),
            )
            source = {"name": origin.get("name") if origin else "manual", "mode": origin.get("mode") if origin else "manual"}
            result.append({**payload, "source": source, "match": _match_api(match)})
        if scope == "relevant":
            result.sort(
                key=lambda item: (
                    (item.get("match") or {}).get("score") or 0,
                    item.get("posted_at") or "",
                ),
                reverse=True,
            )
            total = len(result)
            result = result[: min(limit, 200)]
        return {"items": result, "total": total}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = ctx.jobs.get_job(job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        match = ctx.matches.latest(job_id)
        job["match"] = _match_api(match)
        job["evidence"] = (match or {}).get("evidence", [])
        first = (job.get("origins") or [{}])[0]
        job["source"] = {"name": first.get("source_name") or "manual", "mode": first.get("source_mode") or "manual"}
        return job

    @app.post("/api/jobs/{job_id}/match")
    def match_job(job_id: str) -> dict[str, Any]:
        return matching.run_match(ctx, job_id, force=True)

    @app.get("/api/jobs/{job_id}/match")
    def get_match(job_id: str) -> dict[str, Any]:
        match = ctx.matches.latest(job_id)
        if match is None:
            match = matching.run_match(ctx, job_id)
        return match

    @app.patch("/api/jobs/{job_id}/state")
    def job_state(job_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.jobs.set_user_state(job_id, **{key: value for key, value in body.items() if key in {"inbox_state", "feedback", "feedback_reason", "notes"}})

    @app.post("/api/jobs/{job_id}/feedback")
    def job_feedback(job_id: str, body: Feedback) -> dict[str, Any]:
        return matching.feedback(ctx, job_id, body.signal, body.reasons, body.note)

    @app.post("/api/jobs/import")
    def import_job(body: ImportJob) -> dict[str, Any]:
        return source_service.import_url(ctx, body.url, description=body.description, company=body.company, title=body.title)

    @app.post("/api/jobs/{job_id}/research")
    def build_research(job_id: str) -> dict[str, Any]:
        return research_service.build(ctx, job_id)

    @app.get("/api/jobs/{job_id}/research")
    def get_research(job_id: str) -> dict[str, Any]:
        return research_service.get(ctx, job_id)

    @app.post("/api/jobs/{job_id}/tailor")
    def tailor_job(job_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return tailoring.generate(
            ctx,
            job_id,
            kinds=body.get("kinds") or ["cv", "cover_letter"],
            base_cv_id=body.get("base_cv_id"),
            tone=str(body.get("tone") or "direct"),
            length=str(body.get("length") or "standard"),
            use_model=bool(body.get("use_model")),
            force=bool(body.get("force")),
        )

    @app.post("/api/jobs/{job_id}/application")
    def create_application(job_id: str, body: ApplicationCreate | None = None) -> dict[str, Any]:
        return application_service.create(ctx, job_id, (body.state if body else "discovered"))

    @app.get("/api/profile")
    def get_profile() -> dict[str, Any]:
        profile = ctx.profile.get() or {}
        return {
            **profile,
            "completeness": profile_service.completeness(ctx),
            "cv_bases": ctx.profile.list_cv_bases(),
            "skill_suggestions": profile_service.skill_suggestions(ctx),
        }

    @app.patch("/api/profile")
    def patch_profile(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.profile.update_profile(body)

    @app.put("/api/profile/preferences")
    def put_preferences(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.profile.update_preferences(body)

    @app.put("/api/profile/constraints")
    def put_constraints(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.profile.update_constraints(body)

    @app.post("/api/profile/import")
    async def import_profile(file: UploadFile | None = File(default=None), text: str = Form(default="")) -> dict[str, Any]:
        if file is not None:
            payload = await file.read()
            return profile_service.import_cv(ctx, filename=file.filename or "cv", payload=payload)
        if text.strip():
            return profile_service.import_text(ctx, text=text)
        raise HTTPException(400, "Provide a file or pasted CV text")

    @app.post("/api/profile/import/accept")
    def accept_proposals(body: Proposals) -> dict[str, Any]:
        return {"facts": profile_service.accept_proposals(ctx, body.proposals)}

    @app.get("/api/facts")
    def facts(kind: str = "", include_archived: bool = False) -> dict[str, Any]:
        items = ctx.profile.list_facts(include_archived=include_archived)
        if kind:
            items = [item for item in items if item.get("kind") == kind]
        return {"items": items}

    @app.post("/api/facts")
    def create_fact(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.profile.create_fact(body)

    @app.patch("/api/facts/{fact_id}")
    def patch_fact(fact_id: str, body: FactPatch) -> dict[str, Any]:
        return ctx.profile.update_fact(fact_id, body.fields)

    @app.delete("/api/facts/{fact_id}")
    def delete_fact(fact_id: str) -> dict[str, Any]:
        ctx.profile.archive_fact(fact_id)
        return {"ok": True}

    @app.get("/api/cv-bases")
    def cv_bases() -> dict[str, Any]:
        return {"items": ctx.profile.list_cv_bases()}

    @app.get("/api/sources")
    def sources(pack: str = "", enabled: bool | None = None) -> dict[str, Any]:
        items = [source_service.source_view(source) for source in ctx.jobs.list_sources()]
        if pack:
            items = [item for item in items if item.get("pack") == pack]
        if enabled is not None:
            items = [item for item in items if bool(item.get("enabled")) is enabled]
        return {"items": items}

    @app.get("/api/sources/health")
    def sources_health() -> dict[str, Any]:
        return {"items": source_service.source_health(ctx)}

    @app.get("/api/sources/packs")
    def source_packs() -> dict[str, Any]:
        return {"items": source_service.list_packs()}

    @app.patch("/api/sources/{source_id}")
    def patch_source(source_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return ctx.jobs.update_source(source_id, body)

    @app.post("/api/sources/follow")
    def follow_company(body: FollowCompany) -> dict[str, Any]:
        return source_service.follow_company(ctx, body.company)

    @app.post("/api/sources/{source_id}/scan")
    def scan_source(source_id: str) -> dict[str, Any]:
        return source_service.scan_source(ctx, source_id, trigger="api")

    @app.post("/api/sources/{source_id}/search-link")
    def search_link(source_id: str, body: SearchLink) -> dict[str, Any]:
        source = ctx.jobs.get_source(source_id) or ctx.jobs.get_source_by_slug(source_id)
        if source is None:
            raise HTTPException(404, "Source not found")
        return {"url": source_service.search_link(ctx, str(source["id"]), query=body.query, location=body.location, remote=body.remote, language=body.language)}

    @app.get("/api/offers")
    def offers(status: str = "") -> dict[str, Any]:
        return {"items": offer_service.list_offers(ctx, status=status)}

    @app.post("/api/offers")
    def create_offer(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return offer_service.create(ctx, body)

    @app.get("/api/offers/compare")
    def compare_offers(ids: str = "") -> dict[str, Any]:
        return offer_service.compare(ctx, [item for item in ids.split(",") if item])

    @app.get("/api/offers/{offer_id}")
    def get_offer(offer_id: str) -> dict[str, Any]:
        return offer_service.get(ctx, offer_id)

    @app.patch("/api/offers/{offer_id}")
    def patch_offer(offer_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return offer_service.update(ctx, offer_id, body)

    @app.get("/api/offers/{offer_id}/negotiation")
    def offer_negotiation(offer_id: str) -> dict[str, str]:
        return offer_service.negotiation(ctx, offer_id)

    @app.post("/api/offers/{offer_id}/accept")
    def accept_offer(offer_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return offer_service.accept(ctx, offer_id, start_date=str(body.get("start_date") or ""))

    @app.post("/api/offers/{offer_id}/practice")
    def practice_negotiation(offer_id: str) -> dict[str, Any]:
        return agents.negotiation_practice(offer_id)

    @app.get("/api/applications")
    def applications(state: str = "", q: str = "") -> dict[str, Any]:
        return {"items": application_service.list_applications(ctx, state=state, q=q)}

    @app.post("/api/applications")
    def create_app(body: ApplicationCreate) -> dict[str, Any]:
        return application_service.create(ctx, body.job_id, body.state)

    @app.get("/api/applications/{application_id}")
    def get_app(application_id: str) -> dict[str, Any]:
        return application_service.get(ctx, application_id)

    @app.get("/api/applications/{application_id}/package")
    def application_package(application_id: str) -> dict[str, Any]:
        return application_service.package(ctx, application_id)

    @app.post("/api/applications/{application_id}/transition")
    def transition_app(application_id: str, body: Transition) -> dict[str, Any]:
        return application_service.transition(
            ctx,
            application_id,
            body.state,
            note=body.note,
            channel=body.channel,
            confirmation_ref=body.confirmation_ref,
        )

    @app.post("/api/applications/{application_id}/followups")
    def create_followup(application_id: str, body: FollowupCreate) -> dict[str, Any]:
        return application_service.add_followup(ctx, application_id, body.due_at, body.kind, body.note)

    @app.post("/api/applications/{application_id}/followups/draft")
    def draft_followup(application_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return application_service.draft_followup(
            ctx,
            application_id,
            due_at=str(body.get("due_at") or ""),
            kind=str(body.get("kind") or "follow_up"),
        )

    @app.patch("/api/followups/{followup_id}")
    def patch_followup(followup_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return application_service.update_followup(ctx, followup_id, body)

    @app.get("/api/interviews")
    def interviews(status: str = "", upcoming: bool = False) -> dict[str, Any]:
        return {"items": interview_service.list_interviews(ctx, status=status, upcoming=upcoming)}

    @app.post("/api/interviews")
    def create_interview(body: InterviewCreate) -> dict[str, Any]:
        return interview_service.create(ctx, **body.model_dump())

    @app.get("/api/interviews/{interview_id}")
    def get_interview(interview_id: str) -> dict[str, Any]:
        return interview_service.get(ctx, interview_id)

    @app.patch("/api/interviews/{interview_id}")
    def patch_interview(interview_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return interview_service.update(ctx, interview_id, body)

    @app.post("/api/interviews/{interview_id}/prepare")
    def prepare_interview(interview_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return interview_service.prepare(
            ctx, interview_id, use_model=bool(body.get("use_model", True))
        )

    @app.post("/api/interviews/{interview_id}/practice")
    def practice_interview(interview_id: str) -> dict[str, Any]:
        return agents.interview_practice(interview_id)

    @app.post("/api/interviews/{interview_id}/study")
    def build_study_plan(interview_id: str) -> dict[str, Any]:
        return interview_service.build_study_plan(ctx, interview_id)

    @app.post("/api/interviews/{interview_id}/debrief")
    def debrief_interview(interview_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return interview_service.debrief(
            ctx,
            interview_id,
            went_well=str(body.get("went_well") or ""),
            went_poorly=str(body.get("went_poorly") or ""),
            questions=body.get("questions") or [],
            next_step=str(body.get("next_step") or ""),
        )

    @app.get("/api/interviews/{interview_id}/thank-you")
    def interview_thank_you(interview_id: str) -> dict[str, str]:
        return interview_service.thank_you_draft(ctx, interview_id)

    @app.patch("/api/interviews/study/{topic_id}")
    def update_study_topic(topic_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return interview_service.update_study_topic(
            ctx,
            topic_id,
            status=str(body.get("status") or ""),
            confidence=body.get("confidence"),
            note=str(body.get("note") or ""),
        )

    @app.post("/api/interviews/study/{topic_id}/review")
    def review_study_topic(topic_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return interview_service.review_study_topic(ctx, topic_id, str(body.get("result") or "good"))

    @app.get("/api/interviews/{interview_id}/calendar.ics")
    def interview_calendar(interview_id: str) -> Response:
        return Response(
            content=interview_service.calendar_ics(ctx, interview_id),
            media_type="text/calendar",
            headers={"Content-Disposition": f'attachment; filename="scout-interview-{interview_id}.ics"'},
        )

    @app.get("/api/generated-documents")
    def documents(job_id: str = "", application_id: str = "", kind: str = "", status: str = "") -> dict[str, Any]:
        return {"items": tailoring.list_documents(ctx, job_id=job_id, application_id=application_id, kind=kind, status=status)}

    @app.get("/api/generated-documents/{document_id}")
    def get_document(document_id: str) -> dict[str, Any]:
        return tailoring.get(ctx, document_id)

    @app.patch("/api/generated-documents/{document_id}")
    def patch_document(document_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return tailoring.update(ctx, document_id, body)

    @app.post("/api/generated-documents/{document_id}/validate")
    def validate_document(document_id: str) -> dict[str, Any]:
        return tailoring.validate(ctx, document_id)

    @app.post("/api/generated-documents/{document_id}/claims/{claim_id}/confirm")
    def confirm_claim(document_id: str, claim_id: str, body: Approve = Body(default=Approve())) -> dict[str, Any]:
        return tailoring.confirm_claim(ctx, claim_id, body.note)

    @app.get("/api/generated-documents/{document_id}/diff")
    def diff_document(document_id: str, against: str = "base") -> dict[str, Any]:
        return tailoring.diff(ctx, document_id, against)

    @app.post("/api/generated-documents/{document_id}/approve-export")
    def approve_export(document_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        return tailoring.approve_export(ctx, [document_id], formats=body.get("formats") or ["md", "html"], note=str(body.get("note") or ""))

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        return {
            "agent": {
                "provider": cfg.ai_provider,
                "model": cfg.ai_model or "deepseek-v4-flash",
                "base_url": cfg.ai_base_url or "https://api.deepseek.com",
                "max_iterations": cfg.agent_max_iterations,
                "max_tool_calls": cfg.agent_max_tool_calls,
                "timeout_seconds": cfg.agent_timeout_seconds,
                "daily_token_budget": cfg.agent_daily_token_budget,
            },
            "worker": {"enabled": cfg.worker_enabled, "scan_interval_hours": cfg.scan_interval_hours, "brief_time": cfg.brief_time},
            "secrets": [ctx.secret_meta(name) for name in ("llm_api_key", "adzuna_app_key", "jooble_api_key", "careerjet_affid", "comeet_token")],
        }

    @app.put("/api/settings/secrets/{name}")
    def put_secret(name: str, body: SecretValue) -> dict[str, Any]:
        return ctx.set_secret(name, body.value)

    @app.delete("/api/settings/secrets/{name}")
    def delete_secret(name: str) -> dict[str, Any]:
        ctx.delete_secret(name)
        return {"ok": True}

    @app.get("/api/outbox")
    def outbox(limit: int = 50) -> dict[str, Any]:
        return {"items": email_service.list_outbox(ctx, limit=limit)}

    @app.get("/api/inbox")
    def inbox(limit: int = 50) -> dict[str, Any]:
        return {"items": inbox_service.list_inbox(ctx, limit=limit)}

    @app.post("/api/inbox/import")
    async def import_email(file: UploadFile = File(...)) -> dict[str, Any]:
        payload = await file.read()
        return inbox_service.import_eml(ctx, payload, filename=file.filename or "message.eml")

    @app.post("/api/inbox/sync")
    def sync_inbox(limit: int = 20) -> dict[str, Any]:
        return inbox_service.sync_imap(ctx, limit=limit)

    @app.patch("/api/inbox/{email_id}")
    def patch_inbox(email_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return inbox_service.mark(ctx, email_id, str(body.get("status") or "read"))

    @app.get("/api/learning")
    def learning_summary() -> dict[str, Any]:
        return learning.summary(ctx)

    @app.get("/api/ops/audit")
    def audit(limit: int = 100, entity_type: str = "", entity_id: str = "") -> dict[str, Any]:
        return {"items": ctx.ops.audit_list(limit=min(limit, 500), entity_type=entity_type, entity_id=entity_id)}

    @app.get("/api/ops/runs")
    def runs(limit: int = 50, kind: str = "") -> dict[str, Any]:
        return {"items": ctx.ops.list_runs(limit=limit, kind=kind)}

    @app.get("/api/review")
    def weekly_review() -> dict[str, Any]:
        return review_service.current(ctx)

    @app.post("/api/review")
    def build_weekly_review() -> dict[str, Any]:
        return review_service.build(ctx)

    @app.get("/api/ops/backup")
    def backup_data() -> FileResponse:
        stamp = utc_now().replace(":", "").replace("-", "").replace("+0000", "Z")
        path = ctx.settings.backups_dir / f"scout-{stamp}.db"
        ctx.db.backup(path)
        ctx.audit("db.backup", "database", path.name, "Downloaded a consistent SQLite backup")
        return FileResponse(path, filename=path.name, media_type="application/octet-stream")

    @app.get("/api/ops/export")
    def export_data() -> JSONResponse:
        from ...application.export import export_payload

        payload = export_payload(ctx)
        return JSONResponse(payload, headers={"Content-Disposition": "attachment; filename=scout-export.json"})

    app.mount(
        "/assets",
        StaticFiles(directory=str(DIST / "assets")) if (DIST / "assets").is_dir() else StaticFiles(directory=str(DIST)) if DIST.is_dir() else StaticFiles(directory=str(Path(__file__).resolve().parent)),
        name="assets",
    )

    @app.get("/", response_class=HTMLResponse)
    @app.get("/{path:path}", response_class=HTMLResponse)
    def spa(path: str = "") -> Any:
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        if path:
            candidate = (DIST / path).resolve()
            try:
                candidate.relative_to(DIST.resolve())
            except ValueError:
                raise HTTPException(404, "Not found") from None
            if candidate.is_file():
                return FileResponse(candidate)
        index = DIST / "index.html"
        if index.is_file():
            return HTMLResponse(
                index.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(
            "<!doctype html><html><body style='font-family:Georgia;padding:40px;max-width:720px;margin:auto'>"
            "<h1>Scout</h1><p>The API is running, but the web UI has not been built yet.</p>"
            "<p>Run <code>cd web &amp;&amp; npm install &amp;&amp; npm run build</code>, then reload.</p>"
            "<p><a href='/api/health'>/api/health</a> · <a href='/api/docs'>/api/docs</a></p>"
            "</body></html>"
        )

    return app


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _job_api(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": job.get("id"),
        "title": job.get("title"),
        "company": job.get("company"),
        "location": job.get("location"),
        "city": job.get("city"),
        "country": job.get("country"),
        "remote_mode": job.get("remote_mode"),
        "employment_type": job.get("employment_type"),
        "seniority": job.get("seniority"),
        "salary": {
            "min": job.get("salary_min"),
            "max": job.get("salary_max"),
            "currency": job.get("salary_currency"),
            "period": job.get("salary_period"),
        },
        "url": job.get("url"),
        "apply_url": job.get("apply_url"),
        "status": job.get("status"),
        "posted_at": job.get("posted_at"),
        "inbox_state": job.get("inbox_state", "new"),
        "application_id": (job.get("application") or {}).get("id") if isinstance(job.get("application"), dict) else None,
    }


def _match_api(match: dict[str, Any] | None) -> dict[str, Any] | None:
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
