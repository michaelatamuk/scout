"""Agent use cases: create runs, mission steps, chat, and the daily plan."""

from __future__ import annotations

from typing import Any

from ..application import offers as offer_service
from ..application import review as review_service
from ..application.context import Context
from ..application.missions import mission_prompt
from ..application.sources import source_health
from ..domain.clock import day_key, is_due, utc_now
from ..domain.errors import NotFound, Validation
from .runtime import OpenJiuwenRuntime

COVERAGE = [
    {"journey": "onboarding_positioning", "agent": True, "label": "Onboarding and career positioning"},
    {"journey": "source_portfolio", "agent": True, "label": "Source portfolio and monitoring"},
    {"journey": "daily_planning", "agent": True, "label": "Daily planning and brief"},
    {"journey": "job_discovery", "agent": True, "label": "Job discovery and triage"},
    {"journey": "job_investigation", "agent": True, "label": "Job investigation and why"},
    {"journey": "tailoring", "agent": True, "label": "Tailoring and cover letter"},
    {"journey": "application", "agent": True, "label": "Application preparation and tracking"},
    {"journey": "follow_up", "agent": True, "label": "Follow-up and replies"},
    {"journey": "interview_prep", "agent": True, "label": "Interview preparation"},
    {"journey": "outcome_learning", "agent": True, "label": "Outcome learning"},
    {"journey": "approval", "agent": False, "label": "Approval decisions"},
    {"journey": "data_control", "agent": False, "label": "Data export/delete/settings"},
]


class AgentService:
    def __init__(self, app: Context) -> None:
        self.app = app
        self.runtime = OpenJiuwenRuntime(app)

    def create_run(
        self,
        *,
        kind: str,
        goal: str,
        mission_id: str = "",
        trigger: str = "web",
        session_id: str | None = None,
    ) -> dict[str, Any]:
        if kind not in {
            "chat",
            "daily_brief",
            "mission_step",
            "scan_triage",
            "interview_prep",
            "followup",
            "source_repair",
            "negotiation",
        }:
            raise Validation(f"Unknown agent run kind: {kind}")
        if mission_id and self.app.missions.get(mission_id) is None:
            raise NotFound("Mission")
        provider = self.app.settings.ai_provider if self.app.settings.ai_provider != "rules" else "DeepSeek"
        model = self.app.settings.ai_model or "deepseek-v4-flash"
        return self.app.agent.create_run(
            kind=kind,
            goal=goal,
            mission_id=mission_id,
            trigger=trigger,
            session_id=session_id or kind,
            model_provider=provider,
            model_name=model,
            prompt_version=self.app.settings.prompt_version,
        )

    def start(self, run_id: str) -> dict[str, Any]:
        run = self.app.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        self.runtime.start_background(run_id)
        return run

    async def run_now(self, run_id: str) -> dict[str, Any]:
        await self.runtime.start(run_id)
        return self.app.agent.detail(run_id)

    def resume(self, run_id: str, interrupt_id: str, response: dict[str, Any]) -> dict[str, Any]:
        run = self.app.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        self.runtime.resume_background(run_id, interrupt_id, response)
        return run

    # -- mission / chat --------------------------------------------------
    def chat(self, goal: str, mission_id: str = "") -> dict[str, Any]:
        run = self.create_run(kind="chat", goal=goal, mission_id=mission_id)
        self.start(str(run["id"]))
        return run

    def mission_step(self, mission_id: str, step_id: str | None = None) -> dict[str, Any]:
        mission = self.app.missions.get(mission_id)
        if mission is None:
            raise NotFound("Mission")
        step = None
        if step_id:
            step = next((item for item in mission.get("steps", []) if item.get("id") == step_id), None)
        active = next(
            (
                item
                for item in mission.get("steps", [])
                if item.get("status") in {"running", "waiting"} and item.get("agent_run_id")
            ),
            None,
        )
        if active is not None:
            existing = self.app.agent.get_run(str(active["agent_run_id"]))
            if existing is not None and existing.get("status") in {"queued", "running", "waiting"}:
                return existing
        step = step or self.app.missions.next_action(mission_id)
        if step is None:
            raise Validation("This mission has no queued step.")
        goal = mission_prompt(mission, step, self.app)
        run = self.create_run(kind="mission_step", goal=goal, mission_id=mission_id)
        self.app.missions.update(mission_id, {"status": "active"})
        if step:
            self.app.missions.update_step(str(step["id"]), {"status": "running", "agent_run_id": run["id"]})
            self.app.missions.add_event(
                mission_id, "step.started", f"Agent started: {step.get('title')}", agent_run_id=str(run["id"])
            )
        self.start(str(run["id"]))
        return run

    def daily_brief(self) -> dict[str, Any]:
        goal = "Run the daily chief-of-staff review and publish today's brief."
        run = self.create_run(kind="daily_brief", goal=goal, trigger="worker")
        self.start(str(run["id"]))
        return run

    def scan_triage(self) -> dict[str, Any]:
        return self.chat(
            "Scan the configured sources, deduplicate, evaluate new roles, and report the strongest matches with evidence."
        )

    def interview_prep(self, interview_id: str) -> dict[str, Any]:
        interview = self.app.interviews.get(interview_id)
        if interview is None:
            raise NotFound("Interview")
        goal = f"Prepare for interview {interview_id} using the role, requirements, and my facts."
        run = self.create_run(kind="interview_prep", goal=goal)
        self.start(str(run["id"]))
        return run

    def interview_practice(self, interview_id: str) -> dict[str, Any]:
        interview = self.app.interviews.get(interview_id)
        if interview is None:
            raise NotFound("Interview")
        goal = (
            f"Run a mock interview for interview {interview_id}. Use interviews_prepare to load the "
            "questions and stories, then ask me one question at a time. Wait for my answer, give concise "
            "feedback, and ask the next question. Do not invent experience or facts."
        )
        run = self.create_run(kind="interview_prep", goal=goal, session_id=f"interview-{interview_id}")
        self.start(str(run["id"]))
        return run

    def negotiation_practice(self, offer_id: str) -> dict[str, Any]:
        offer = self.app.offers.get(offer_id)
        if offer is None:
            raise NotFound("Offer")
        goal = (
            f"Run a mock negotiation for offer {offer_id} at {offer.get('company') or 'the company'}. "
            "Use offers action=negotiation to load the draft, then play the recruiter. Start with their "
            "counter-argument, ask me one question at a time, and give short feedback on my answers. "
            "Stay realistic and do not promise anything on my behalf."
        )
        run = self.create_run(kind="negotiation", goal=goal, session_id=f"offer-{offer_id}")
        self.start(str(run["id"]))
        return run

    def followup_review(self) -> dict[str, Any]:
        run = self.create_run(
            kind="followup",
            goal="Review due follow-ups and stale applications. Draft only; request approval before sending.",
            trigger="worker",
        )
        self.start(str(run["id"]))
        return run

    # -- read ------------------------------------------------------------
    def today(self) -> dict[str, Any]:
        brief = self.app.ops.get_brief(day_key()) or self.app.ops.latest_brief()
        missions = self.app.missions.list_missions(limit=20)
        approvals = self.app.approvals.list(status="pending", limit=20)
        followups = self.app.applications.due_followups(utc_now())
        interviews = self.app.interviews.list_interviews(upcoming=True)
        return {
            "date": day_key(),
            "brief": brief,
            "missions": missions,
            "approvals": approvals,
            "followups": followups,
            "interviews": interviews,
            "study_next": self._study_next(),
            "offers": (offer_service.compare(self.app).get("offers") or [])[:3],
            "weekly": review_service.current(self.app),
            "sources": source_health(self.app),
            "coverage": self.coverage(),
        }

    def _study_next(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for interview in self.app.interviews.list_interviews(upcoming=True):
            for topic in self.app.interviews.study_topics(str(interview["id"])):
                if topic.get("status") == "confident" and not is_due(topic.get("next_review_at")):
                    continue
                items.append(
                    {
                        "interview_id": interview.get("id"),
                        "interview_title": interview.get("job_title") or interview.get("stage"),
                        "company": interview.get("job_company"),
                        "scheduled_at": interview.get("scheduled_at"),
                        "topic_id": topic.get("id"),
                        "topic": topic.get("title"),
                        "why": topic.get("why"),
                        "practice": topic.get("practice"),
                        "status": topic.get("status"),
                        "confidence": topic.get("confidence"),
                        "next_review_at": topic.get("next_review_at"),
                        "resources": topic.get("resources") or [],
                    }
                )
                if len(items) >= 3:
                    return items
        return items

    def coverage(self) -> dict[str, Any]:
        agentic = sum(1 for item in COVERAGE if item["agent"])
        return {
            "items": COVERAGE,
            "agentic": agentic,
            "total": len(COVERAGE),
            "percent": round(100 * agentic / len(COVERAGE)),
        }

