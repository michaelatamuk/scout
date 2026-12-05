"""Interview preparation grounded in requirements and facts."""

from __future__ import annotations

from typing import Any

from ..domain.errors import NotFound, Validation
from ..domain.text import truncate
from .context import Context


def create(
    ctx: Context,
    *,
    application_id: str | None = None,
    job_id: str | None = None,
    stage: str = "screen",
    scheduled_at: str | None = None,
    duration_minutes: int = 45,
    format: str = "video",
    location: str = "",
    interviewers: list[dict[str, Any]] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    if not application_id and not job_id:
        raise Validation("An interview needs an application_id or job_id")
    if application_id and not ctx.applications.get(application_id):
        raise NotFound("Application")
    if job_id and not ctx.jobs.get_job(job_id):
        raise NotFound("Job")
    interview = ctx.interviews.create(
        {
            "application_id": application_id,
            "job_id": job_id,
            "stage": stage,
            "scheduled_at": scheduled_at,
            "duration_minutes": duration_minutes,
            "format": format,
            "location": location,
            "interviewers": interviewers or [],
            "notes": notes,
        }
    )
    ctx.audit("interview.created", "interview", str(interview["id"]), f"Created {stage} interview")
    return interview


def get(ctx: Context, interview_id: str) -> dict[str, Any]:
    interview = ctx.interviews.get(interview_id)
    if interview is None:
        raise NotFound("Interview")
    return interview


def list_interviews(ctx: Context, *, status: str = "", upcoming: bool = False) -> list[dict[str, Any]]:
    return ctx.interviews.list_interviews(status=status, upcoming=upcoming)


def update(ctx: Context, interview_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    updated = ctx.interviews.update(interview_id, fields)
    ctx.audit("interview.updated", "interview", interview_id, "Interview updated")
    return updated


def prepare(ctx: Context, interview_id: str) -> dict[str, Any]:
    interview = get(ctx, interview_id)
    job = context_job(ctx, interview)
    if job is None:
        raise Validation("The interview has no job to prepare from.")
    requirements = ctx.jobs.list_requirements(str(job["id"]))
    facts = ctx.profile.list_facts()
    achievements = [fact for fact in facts if fact.get("kind") == "achievement"]
    match = ctx.matches.latest(str(job["id"]))
    evidence = {str(item.get("requirement_id")): item for item in (match or {}).get("evidence", [])}
    questions: list[dict[str, Any]] = []
    for requirement in requirements[:12]:
        if requirement.get("kind") not in {"must_have", "nice_to_have"}:
            continue
        skill = str(requirement.get("skill") or requirement.get("text") or "")
        item = evidence.get(str(requirement.get("id"))) or {}
        if item.get("polarity") == "support":
            questions.append(
                {
                    "category": "must-have" if requirement.get("kind") == "must_have" else "nice-to-have",
                    "question": f"Walk me through a concrete example of your work with {skill}.",
                    "why": f"The posting asks: â€œ{truncate(str(requirement.get('quote') or ''), 220)}â€",
                    "fact_ids": [item.get("fact_id")] if item.get("fact_id") else [],
                }
            )
        else:
            questions.append(
                {
                    "category": "gap",
                    "question": f"This role asks for {skill}. What is your closest experience, and how would you close the gap?",
                    "why": f"The posting asks: â€œ{truncate(str(requirement.get('quote') or ''), 220)}â€",
                    "fact_ids": [],
                }
            )
    for achievement in achievements[:6]:
        title = str(achievement.get("title") or achievement.get("detail") or "an achievement")
        result = str(achievement.get("metric") or achievement.get("scope") or "result not recorded")
        questions.append(
            {
                "category": "behavioral",
                "question": f"Tell me about {title}.",
                "why": "Behavioral question built from a verified achievement.",
                "fact_ids": [achievement.get("id")],
                "suggested_answer_md": (
                    f"Situation: {achievement.get('organization') or 'your role'}. "
                    f"Action: {achievement.get('detail') or title}. Result: {result}."
                ),
            }
        )
    questions.extend(
        [
            {
                "category": "ask-them",
                "question": "What does success look like in the first 90 days?",
                "why": "Role clarity.",
                "fact_ids": [],
            },
            {
                "category": "ask-them",
                "question": "How does the team measure reliability and quality?",
                "why": "Engineering culture and expectations.",
                "fact_ids": [],
            },
        ]
    )
    ctx.interviews.replace_questions(interview_id, questions)
    stories = []
    for achievement in achievements[:4]:
        stories.append(
            {
                "title": str(achievement.get("title") or "Achievement"),
                "situation": str(achievement.get("organization") or ""),
                "task": str(achievement.get("role") or ""),
                "action": str(achievement.get("detail") or ""),
                "result": str(achievement.get("metric") or achievement.get("scope") or "result not recorded"),
                "fact_ids": [achievement.get("id")],
            }
        )
    # Replace only if the user has no stories yet.
    if not ctx.interviews.stories(interview_id):
        for story in stories:
            ctx.interviews.add_story(interview_id, story)
    ctx.audit(
        "interview.prepared",
        "interview",
        interview_id,
        f"Prepared {len(questions)} questions and {len(stories)} STAR stories",
    )
    return get(ctx, interview_id)


def context_job(ctx: Context, interview: dict[str, Any]) -> dict[str, Any] | None:
    job_id = interview.get("job_id")
    if not job_id and interview.get("application_id"):
        app = ctx.applications.get(str(interview["application_id"]))
        job_id = (app or {}).get("job_id")
    return ctx.jobs.get_job(str(job_id)) if job_id else None


def save_research(ctx: Context, job_id: str, content_md: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    if not sources:
        raise Validation("Company research requires at least one source")
    research = ctx.interviews.put_research(job_id, str(job.get("company") or ""), content_md, sources)
    ctx.audit("research.saved", "job", job_id, "Company research saved")
    return research

