"""Interview preparation grounded in requirements and facts."""

from __future__ import annotations

import json
from typing import Any

from ..adapters.llm.client import ChatClient
from ..domain.clock import parse_time, plus_days, utc_now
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


def _model_questions(
    ctx: Context,
    job: dict[str, Any],
    requirements: list[dict[str, Any]],
    facts: list[dict[str, Any]],
    fallback: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    key = ctx.secret_value("llm_api_key")
    if not key:
        return fallback
    fact_lines = "\n".join(
        f"- {fact.get('kind')}: {fact.get('title')} | {fact.get('detail') or ''} | "
        f"{fact.get('organization') or ''} | {fact.get('metric') or ''}"
        for fact in facts[:12]
    )
    skills = ", ".join(
        str(item.get("skill") or "") for item in requirements if item.get("skill")
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You prepare a candidate for one job interview. Use only the FACTS for candidate "
                "claims. Never invent experience, employers, dates, numbers or skills. "
                "Return a JSON array only. Each item: {category, question, why}. "
                "Categories: must-have, gap, behavioral, ask-them."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Company: {job.get('company') or ''}\n"
                f"Role: {job.get('title') or ''}\n"
                f"Requirements: {skills}\n\n"
                f"FACTS:\n{fact_lines}\n\n"
                "Write 8-10 questions: 2 must-have, 2 gap, 3 behavioral, 2 ask-them. "
                "Behavioral questions must be answerable from the FACTS."
            ),
        },
    ]
    try:
        text = ChatClient(ctx.settings.ai_base_url, key, ctx.settings.ai_model).complete(
            messages, temperature=0.2, max_tokens=2500
        )
        start = text.find("[")
        end = text.rfind("]")
        if start < 0 or end <= start:
            return fallback
        payload = json.loads(text[start : end + 1])
    except Exception:
        return fallback
    questions: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question") or "").strip()
        if not question:
            continue
        questions.append(
            {
                "category": str(item.get("category") or "behavioral"),
                "question": question,
                "why": str(item.get("why") or "Prepared from the role and your facts."),
                "fact_ids": [],
            }
        )
    return questions[:12] if len(questions) >= 5 else fallback


def prepare(ctx: Context, interview_id: str, *, use_model: bool = False) -> dict[str, Any]:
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
    if use_model:
        questions = _model_questions(ctx, job, requirements, facts, questions)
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
    if not ctx.interviews.study_topics(interview_id):
        build_study_plan(ctx, interview_id)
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


_STUDY_RESOURCES: dict[str, list[dict[str, str]]] = {
    "postgresql": [
        {"name": "PostgreSQL documentation", "url": "https://www.postgresql.org/docs/"},
        {"name": "Use The Index, Luke", "url": "https://use-the-index-luke.com/"},
    ],
    "python": [{"name": "Python documentation", "url": "https://docs.python.org/3/"}],
    "kafka": [{"name": "Apache Kafka documentation", "url": "https://kafka.apache.org/documentation/"}],
    "docker": [{"name": "Docker documentation", "url": "https://docs.docker.com/"}],
    "kubernetes": [{"name": "Kubernetes documentation", "url": "https://kubernetes.io/docs/"}],
    "spark": [{"name": "Apache Spark documentation", "url": "https://spark.apache.org/docs/latest/"}],
    "airflow": [{"name": "Apache Airflow documentation", "url": "https://airflow.apache.org/docs/"}],
    "aws": [{"name": "AWS documentation", "url": "https://docs.aws.amazon.com/"}],
    "go": [{"name": "Go documentation", "url": "https://go.dev/doc/"}],
    "java": [{"name": "Java documentation", "url": "https://docs.oracle.com/en/java/"}],
    "scala": [{"name": "Scala documentation", "url": "https://docs.scala-lang.org/"}],
    "sql": [{"name": "SQL tutorial", "url": "https://www.postgresql.org/docs/current/tutorial.html"}],
    "system design": [
        {"name": "System Design Primer", "url": "https://github.com/donnemartin/system-design-primer"}
    ],
}


def _study_resources(skill: str, company: str = "") -> list[dict[str, str]]:
    key = skill.strip().lower().replace("_", " ")
    for name, resources in _STUDY_RESOURCES.items():
        if name in key or key in name:
            return resources
    if company:
        return [
            {
                "name": f"Search {skill} for {company}",
                "url": f"https://www.google.com/search?q={skill}+{company}+interview",
            }
        ]
    return [{"name": f"Search {skill} documentation", "url": f"https://www.google.com/search?q={skill}+documentation"}]


def build_study_plan(ctx: Context, interview_id: str) -> dict[str, Any]:
    interview = get(ctx, interview_id)
    job = context_job(ctx, interview)
    if job is None:
        raise Validation("The interview has no job to prepare from.")
    requirements = ctx.jobs.list_requirements(str(job["id"]))
    match = ctx.matches.latest(str(job["id"])) or {}
    evidence = {str(item.get("requirement_id")): item for item in match.get("evidence", [])}
    topics: list[dict[str, Any]] = []
    for requirement in requirements:
        if requirement.get("kind") not in {"must_have", "nice_to_have"}:
            continue
        skill = str(requirement.get("skill") or requirement.get("quote") or "").strip()
        if not skill:
            continue
        item = evidence.get(str(requirement.get("id"))) or {}
        gap = item.get("polarity") != "support"
        topics.append(
            {
                "title": skill.replace("_", " ").title(),
                "why": (
                    f"Gap on a {requirement.get('kind', 'role')} requirement: "
                    f"{truncate(str(requirement.get('quote') or skill), 180)}"
                    if gap
                    else f"Important requirement you can strengthen: {truncate(str(requirement.get('quote') or skill), 180)}"
                ),
                "status": "todo",
                "confidence": 0,
                "resources": _study_resources(skill, str(job.get("company") or "")),
                "practice": (
                    f"Write a 5-line explanation of {skill} and one concrete example. "
                    "If you have no example, say so and describe what you would build to learn it."
                ),
            }
        )
    topics.append(
        {
            "title": "Company research",
            "why": "Understand the product, recent news, engineering blog and likely interview topics.",
            "status": "todo",
            "confidence": 0,
            "resources": [
                {
                    "name": f"Search {job.get('company') or 'company'} news and engineering",
                    "url": f"https://www.google.com/search?q={job.get('company') or ''}+engineering+blog+news",
                }
            ],
            "practice": "Write 3 questions to ask them and 3 talking points about their product.",
        }
    )
    topics.append(
        {
            "title": "STAR stories",
            "why": "Behavioral questions need concrete examples from your own facts.",
            "status": "todo",
            "confidence": 0,
            "resources": [],
            "practice": "Prepare 3 STAR stories from your achievements; keep each under 90 seconds.",
        }
    )
    previous = {str(item.get("title") or ""): item for item in ctx.interviews.study_topics(interview_id)}
    for topic in topics:
        existing = previous.get(str(topic.get("title") or ""))
        if existing:
            topic["status"] = existing.get("status") or "todo"
            topic["confidence"] = int(existing.get("confidence") or 0)
            topic["note"] = existing.get("note") or ""
            topic["next_review_at"] = existing.get("next_review_at") or ""
    ctx.interviews.replace_study_topics(interview_id, topics[:7])
    ctx.audit("interview.study_plan", "interview", interview_id, f"Built study plan with {len(topics[:7])} topics")
    return get(ctx, interview_id)


def update_study_topic(
    ctx: Context,
    topic_id: str,
    *,
    status: str = "",
    confidence: int | None = None,
    note: str = "",
) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if status:
        if status not in {"todo", "studying", "confident", "weak"}:
            raise Validation("Unknown study status.")
        fields["status"] = status
        if status == "confident":
            fields["next_review_at"] = plus_days(None, 4)
        elif status in {"weak", "studying"}:
            fields["next_review_at"] = plus_days(None, 1)
        elif status == "todo":
            fields["next_review_at"] = ""
    if confidence is not None:
        fields["confidence"] = max(0, min(100, int(confidence)))
    if note:
        fields["note"] = note
    result = ctx.interviews.update_study_topic(topic_id, fields)
    ctx.audit("interview.study_topic", "study_topic", topic_id, f"Study topic: {result.get('status')}")
    return result


_STUDY_RESULTS = {
    "again": ("weak", 25, 1),
    "good": ("studying", 60, 3),
    "easy": ("confident", 85, 7),
}


def review_study_topic(ctx: Context, topic_id: str, result: str) -> dict[str, Any]:
    if result not in _STUDY_RESULTS:
        raise Validation("Unknown study result.")
    topic = ctx.interviews.get_study_topic(topic_id)
    if topic is None:
        raise NotFound("Study topic")
    status, confidence, days = _STUDY_RESULTS[result]
    updated = ctx.interviews.update_study_topic(
        topic_id,
        {
            "status": status,
            "confidence": confidence,
            "next_review_at": plus_days(None, days),
        },
    ) or {}
    review = ctx.interviews.add_study_review(
        topic_id,
        str(topic.get("interview_id") or ""),
        result=result,
        confidence=confidence,
    )
    ctx.audit(
        "interview.study_review",
        "study_topic",
        topic_id,
        f"Study review: {result} ({status}, {confidence}%)",
    )
    return {**updated, "review": review, "reviews": ctx.interviews.study_reviews(topic_id)[:5]}


def debrief(
    ctx: Context,
    interview_id: str,
    *,
    went_well: str = "",
    went_poorly: str = "",
    questions: list[str] | None = None,
    next_step: str = "",
) -> dict[str, Any]:
    interview = get(ctx, interview_id)
    if not (went_well.strip() or went_poorly.strip() or questions or next_step.strip()):
        raise Validation("Add at least one debrief note.")
    questions = [str(item).strip() for item in (questions or []) if str(item).strip()]
    ctx.interviews.add_debrief(
        interview_id,
        went_well=went_well.strip(),
        went_poorly=went_poorly.strip(),
        questions=questions,
        next_step=next_step.strip(),
    )
    existing_titles = {
        str(item.get("title") or "").strip().lower()
        for item in ctx.interviews.study_topics(interview_id)
    }
    added = 0
    for question in questions[:3]:
        title = truncate(question, 160)
        if title.strip().lower() in existing_titles:
            continue
        ctx.interviews.add_study_topic(
            interview_id,
            {
                "title": title,
                "why": "Asked in your interview; review it before the next round.",
                "status": "weak",
                "confidence": 20,
                "practice": (
                    "Write a 5-line answer grounded in your real facts. If you have no example, "
                    "say so and describe what you would build to learn it."
                ),
                "next_review_at": plus_days(None, 1),
            },
        )
        existing_titles.add(title.strip().lower())
        added += 1
    previous_notes = str(interview.get("notes") or "")
    note = "\n".join(
        part
        for part in (
            previous_notes,
            f"Debrief: {went_well.strip()}" if went_well.strip() else "",
            f"Hard: {went_poorly.strip()}" if went_poorly.strip() else "",
            f"Next: {next_step.strip()}" if next_step.strip() else "",
        )
        if part
    )
    ctx.interviews.update(interview_id, {"status": "completed", "notes": note})
    application_id = str(interview.get("application_id") or "")
    if application_id:
        ctx.applications.add_event(
            application_id,
            "interview",
            "interview",
            "interview.debrief",
            f"Interview debrief saved for {interview_id}",
            ctx.actor,
            {"interview_id": interview_id},
        )
        pending = [
            item
            for item in ctx.applications.followups(application_id)
            if item.get("kind") == "thank_you" and item.get("status") == "pending"
        ]
        if not pending:
            ctx.applications.add_followup(
                application_id,
                plus_days(None, 1),
                "thank_you",
                "Send a thank-you note after the interview",
            )
    ctx.audit(
        "interview.debrief",
        "interview",
        interview_id,
        f"Saved interview debrief; added {added} study topic(s)",
    )
    return get(ctx, interview_id)


def thank_you_draft(ctx: Context, interview_id: str) -> dict[str, str]:
    interview = get(ctx, interview_id)
    job = context_job(ctx, interview)
    if job is None:
        raise Validation("The interview has no job to write from.")
    profile = (ctx.profile.get() or {}).get("profile", {})
    facts = ctx.profile.list_facts()
    skills = [str(fact.get("title") or "") for fact in facts if fact.get("kind") == "skill"][:4]
    interviewers = interview.get("interviewers") or []
    first = interviewers[0].get("name") if interviewers and isinstance(interviewers[0], dict) else ""
    greeting = f"Hi {first}," if first else "Hi team,"
    title = str(job.get("title") or "the role")
    company = str(job.get("company") or "your team")
    focus = ", ".join(skills) if skills else "the engineering problems we discussed"
    body = (
        f"{greeting}\n\n"
        f"Thank you for taking the time to speak with me about the {title} role at {company}. "
        f"I appreciated the conversation and learning more about the team's work.\n\n"
        f"Our discussion reinforced my interest, especially the opportunity to work with {focus}. "
        f"I would be glad to answer any follow-up questions.\n\n"
        f"Best regards,\n{profile.get('full_name') or 'Your name'}"
    )
    return {
        "subject": f"Thank you — {title}",
        "body": body,
        "to": "",
    }


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def calendar_ics(ctx: Context, interview_id: str) -> str:
    interview = get(ctx, interview_id)
    job = context_job(ctx, interview)
    start = parse_time(str(interview.get("scheduled_at") or ""))
    if start is None:
        raise Validation("Set a date and time for the interview before exporting it to a calendar.")
    minutes = int(interview.get("duration_minutes") or 45)
    end = start + __import__("datetime").timedelta(minutes=minutes)
    title = str((job or {}).get("title") or interview.get("stage") or "Interview")
    company = str((job or {}).get("company") or "")
    description = interview.get("notes") or f"Interview preparation in Scout: {title} at {company}."
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Scout//Career Agent//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{interview_id}@scout.local",
        f"DTSTAMP:{utc_now().replace('-', '').replace(':', '').split('+')[0]}Z",
        f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}",
        f"DTEND:{end.strftime('%Y%m%dT%H%M%SZ')}",
        f"SUMMARY:{_ics_escape(f'Interview: {title}' + (f' at {company}' if company else ''))}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"LOCATION:{_ics_escape(str(interview.get('location') or interview.get('format') or 'Online'))}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines)


def save_research(ctx: Context, job_id: str, content_md: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    job = ctx.jobs.get_job(job_id)
    if job is None:
        raise NotFound("Job")
    if not sources:
        raise Validation("Company research requires at least one source")
    research = ctx.interviews.put_research(job_id, str(job.get("company") or ""), content_md, sources)
    ctx.audit("research.saved", "job", job_id, "Company research saved")
    return research

