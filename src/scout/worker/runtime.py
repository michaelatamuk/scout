"""Background worker: scheduled agent goals and catch-up."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime
from typing import Any

from ..agent.service import AgentService
from ..application import missions as mission_service
from ..application import onboarding as onboarding_service
from ..application.context import Context
from ..application.sources import scan_all
from ..domain.clock import parse_time, utc_now
from ..domain.enums import ApplicationState
from ..log import get

log = get("worker")

# Missions the worker may activate and advance without another prompt. They are
# read/evaluate/prepare work; the runtime stops at any human-owned step.
SAFE_AUTOSTART = {"role_evaluation", "market_scan", "source_repair", "interview_prep", "outcome_learning", "application"}


class WorkerRuntime:
    def __init__(self, app: Context, holder: str | None = None) -> None:
        self.app = app
        self.agents = AgentService(app)
        self.holder = holder or f"worker-{uuid.uuid4().hex[:10]}"
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self) -> dict[str, Any]:
        if onboarding_service.status(self.app).get("needed"):
            return {"ok": True, "skipped": "onboarding"}
        if not self.app.ops.acquire_lease(self.holder, ttl_seconds=1800):
            return {"ok": False, "reason": "lease_held"}
        reconciled = self.app.ops.reconcile_runs()
        results: list[dict[str, Any]] = []
        try:
            datetime.now(UTC)
            last_scan = self.app.ops.last_success("scan")
            scan_due = last_scan is None or _elapsed_hours(last_scan.get("finished_at")) >= self.app.settings.scan_interval_hours
            if scan_due:
                run_id = self.app.ops.create_run("scan", utc_now(), catch_up=last_scan is not None)
                self.app.ops.start_run(run_id)
                try:
                    result = scan_all(self.app, trigger="worker", catch_up=last_scan is not None)
                    self.app.ops.finish_run(run_id, "ok", detail=result)
                    results.append({"kind": "scan", "run_id": run_id, **result})
                except Exception as exc:
                    self.app.ops.finish_run(run_id, "failed", error=str(exc))
                    results.append({"kind": "scan", "run_id": run_id, "error": str(exc)})
            brief = self.app.ops.get_brief(datetime.now(UTC).date().isoformat())
            if brief is None:
                run = self.agents.daily_brief()
                results.append({"kind": "daily_brief", "agent_run_id": run["id"]})
            due = self.app.applications.due_followups(utc_now())
            if due:
                run = self.agents.followup_review()
                results.append({"kind": "followup", "agent_run_id": run["id"], "due": len(due)})
            results.extend(self._outcome_missions())
            results.extend(self._advance_missions())
            self.app.ops.renew_lease(self.holder, ttl_seconds=1800)
            return {"ok": True, "holder": self.holder, "reconciled": reconciled, "results": results}
        finally:
            self.app.ops.release_lease(self.holder)

    def _outcome_missions(self) -> list[dict[str, Any]]:
        """Create one learning mission for a newly closed application."""
        existing = {
            str(mission.get("title") or "")
            for mission in self.app.missions.list_missions(limit=50)
            if mission.get("type") == "outcome_learning"
        }
        for state in (
            ApplicationState.REJECTED.value,
            ApplicationState.OFFER.value,
            ApplicationState.WITHDRAWN.value,
        ):
            for application in self.app.applications.list_applications(state=state):
                title = f"Outcome review: {application.get('job_title')} at {application.get('job_company')}"
                if title in existing:
                    continue
                job_id = str(application.get("job_id") or "")
                job = self.app.jobs.get_job(job_id) if job_id else None
                if job is None:
                    continue
                task = mission_service.create(
                    self.app,
                    type="outcome_learning",
                    title=title,
                    goal=(
                        f"Review the {state} outcome for application {application.get('id')} "
                        f"({job.get('title')} at {job.get('company')}). Use learning and facts to "
                        "identify patterns, propose one strategy change, and ask the user to confirm."
                    ),
                    success_criteria="One concrete strategy change proposed and confirmed or rejected by the user.",
                    created_by="agent",
                )
                self.app.missions.add_event(
                    str(task["id"]), "mission.proposed", f"Outcome learning created for {title}"
                )
                return [{"kind": "outcome_learning", "mission_id": task["id"], "application_id": application.get("id")}]
        return []

    def _advance_missions(self) -> list[dict[str, Any]]:
        """Activate one safe agent mission or advance one pending agent step."""
        if not self.app.secret_meta("llm_api_key").get("configured"):
            return []
        started: list[dict[str, Any]] = []
        for mission in self.app.missions.list_missions(status="proposed", limit=10):
            if mission.get("created_by") != "agent" or mission.get("type") not in SAFE_AUTOSTART:
                continue
            self.app.missions.update(str(mission["id"]), {"status": "active"})
            run = self.agents.mission_step(str(mission["id"]))
            started.append(
                {
                    "kind": "mission_started",
                    "mission_id": mission["id"],
                    "agent_run_id": run["id"],
                }
            )
            return started
        for mission in self.app.missions.list_missions(status="active", limit=10):
            detail = self.app.missions.get(str(mission["id"]))
            if not detail:
                continue
            runs = detail.get("runs") or []
            if any(str(item.get("status") or "") in {"queued", "running", "waiting"} for item in runs):
                continue
            step = self.app.missions.next_action(str(mission["id"]))
            if step is None or str(step.get("owner") or "agent") != "agent":
                continue
            run = self.agents.mission_step(str(mission["id"]))
            started.append(
                {
                    "kind": "mission_step",
                    "mission_id": mission["id"],
                    "agent_run_id": run["id"],
                }
            )
            return started
        return started

    def run_forever(self, interval: int = 60) -> None:
        log.info("worker %s started", self.holder)
        while not self._stop.is_set():
            try:
                result = self.run_once()
                log.info("worker tick: %s", result)
            except Exception:
                log.exception("worker tick failed")
            self._stop.wait(max(5, interval))

    def start_background(self, interval: int = 60) -> threading.Thread:
        thread = threading.Thread(target=self.run_forever, args=(interval,), name="scout-worker", daemon=True)
        thread.start()
        return thread


def _elapsed_hours(value: str | None) -> float:
    parsed = parse_time(value)
    if parsed is None:
        return 10_000.0
    return (datetime.now(UTC) - parsed).total_seconds() / 3600
