"""Fictional demo data for a complete, offline first-run experience."""

from __future__ import annotations

from typing import Any

from ..domain.matching.extract import extract_requirements
from .context import Context

PROFILE = {
    "full_name": "Dana Levi",
    "headline": "Senior backend engineer",
    "email": "dana@example.test",
    "location": "Tel Aviv, Israel",
    "country": "IL",
    "timezone": "Asia/Jerusalem",
    "github_url": "https://github.com/example",
    "summary": "Backend engineer focused on reliable data platforms.",
}


JOBS: list[dict[str, Any]] = [
    {
        "title": "Senior Backend Engineer",
        "company": "Acme Cloud",
        "location": "Tel Aviv, Israel",
        "city": "Tel Aviv",
        "country": "IL",
        "remote_mode": "hybrid",
        "employment_type": "full_time",
        "seniority": "senior",
        "salary_min": 45000,
        "salary_max": 60000,
        "salary_currency": "ILS",
        "salary_period": "month",
        "url": "https://example.test/jobs/acme-senior-backend",
        "apply_url": "https://example.test/jobs/acme-senior-backend",
        "posted_at": "2026-12-03T08:00:00+00:00",
        "description_text": """We are hiring a Senior Backend Engineer for the data platform team.
Requirements:
- 5+ years of backend development in Python
- Strong PostgreSQL and distributed systems experience
- Hands-on Kubernetes ownership in production is required
- Experience with Kafka is a plus
- Hybrid, three days per week in Tel Aviv
- Must be authorized to work in Israel
Responsibilities:
- Design and operate event-driven ingestion services
- Partner with data engineering on reliability
""",
    },
    {
        "title": "Staff Platform Engineer",
        "company": "Borealis",
        "location": "Herzliya, Israel",
        "city": "Herzliya",
        "country": "IL",
        "remote_mode": "hybrid",
        "employment_type": "full_time",
        "seniority": "staff",
        "salary_min": 55000,
        "salary_max": 70000,
        "salary_currency": "ILS",
        "salary_period": "month",
        "url": "https://example.test/jobs/borealis-platform",
        "description_text": """Staff platform engineer for a cloud infrastructure team.
- Deep Kubernetes, Terraform and AWS experience required
- Python or Go for tooling
- PostgreSQL and observability
- Hybrid in Herzliya
- Visa sponsorship is not available
""",
    },
    {
        "title": "Backend Developer",
        "company": "Cedar Labs",
        "location": "Remote - Israel",
        "city": "",
        "country": "IL",
        "remote_mode": "remote",
        "employment_type": "full_time",
        "seniority": "mid",
        "salary_min": 35000,
        "salary_max": 45000,
        "salary_currency": "ILS",
        "salary_period": "month",
        "url": "https://example.test/jobs/cedar-backend",
        "description_text": """Backend developer for a remote-first team.
- Python, FastAPI, PostgreSQL
- Docker and CI/CD
- Kafka is a nice to have
- Remote from Israel
""",
    },
]


FACTS: list[dict[str, Any]] = [
    {
        "kind": "experience",
        "title": "Senior Backend Engineer",
        "organization": "Northwind",
        "role": "Senior Backend Engineer",
        "start_date": "2022-01",
        "end_date": "2025-10",
        "location": "Tel Aviv",
        "detail": "Owned ingestion and API services for a B2B data platform.",
        "verified": True,
    },
    {
        "kind": "achievement",
        "parent_index": 0,
        "title": "Ingestion scale",
        "detail": "Built an event-driven ingestion pipeline handling 40M events/day.",
        "metric": "40M events/day",
        "scope": "platform-wide",
        "evidence": "Production dashboard reviewed by VP Engineering.",
        "source_quote": "Built an event-driven ingestion pipeline handling 40M events/day.",
        "verified": True,
    },
    {
        "kind": "achievement",
        "parent_index": 0,
        "title": "Migration",
        "detail": "Led a PostgreSQL migration that cut p95 query latency by 35%.",
        "metric": "35% lower p95",
        "scope": "ingestion APIs",
        "verified": True,
    },
    {
        "kind": "skill",
        "title": "Python",
        "detail": "6 years of production Python services.",
        "verified": True,
    },
    {
        "kind": "skill",
        "title": "PostgreSQL",
        "detail": "Schema design, query tuning, migrations.",
        "verified": True,
    },
    {
        "kind": "skill",
        "title": "Kafka",
        "detail": "Event-driven pipelines and consumers.",
        "verified": True,
    },
    {
        "kind": "skill",
        "title": "Docker",
        "detail": "Containerized services and CI deployments.",
        "verified": True,
    },
    {
        "kind": "education",
        "title": "B.Sc. Computer Science",
        "organization": "Tel Aviv University",
        "start_date": "2014",
        "end_date": "2017",
        "verified": True,
    },
]


def seed_demo(ctx: Context) -> dict[str, Any]:
    ctx.profile.update_profile(PROFILE)
    ctx.profile.update_preferences(
        {
            "target_roles": [{"title": "Backend Engineer", "aliases": ["Backend Developer"], "weight": 1.0}],
            "seniority": ["senior", "staff"],
            "locations": ["Tel Aviv", "Herzliya", "Remote"],
            "remote_modes": ["hybrid", "remote"],
            "employment_types": ["full_time"],
            "min_salary": 40000,
            "salary_currency": "ILS",
            "languages": [{"name": "Hebrew", "level": "fluent"}, {"name": "English", "level": "professional"}],
            "industries_avoid": ["gambling"],
        }
    )
    ctx.profile.update_constraints(
        {
            "work_authorization": ["IL"],
            "needs_visa_countries": [],
            "relocation": "none",
            "max_commute_minutes": 45,
            "notice_period_days": 30,
        }
    )
    created_facts = []
    experience_ids: list[str] = []
    for fact in FACTS:
        payload = dict(fact)
        parent_value = payload.pop("parent_index", None)
        parent_index = int(parent_value) if isinstance(parent_value, int) else None
        if parent_index is not None and parent_index < len(experience_ids):
            payload["parent_id"] = experience_ids[parent_index]
        created = ctx.profile.create_fact(payload)
        created_facts.append(created)
        if created.get("kind") == "experience":
            experience_ids.append(created["id"])
    source = ctx.jobs.get_source_by_slug("manual")
    if source is None:
        source = ctx.jobs.create_source(
            {
                "slug": "demo",
                "name": "Scout demo",
                "adapter": "manual",
                "pack": "global",
                "mode": "manual",
                "compliance": "manual",
                "enabled": True,
                "config": {"allow_manual_fetch": False},
                "notes": "Fictional demo source; safe to remove.",
            }
        )
    job_ids = []
    for _index, job in enumerate(JOBS):
        job_id, _, _ = ctx.jobs.upsert_job(job, source, {"demo": True})
        job_ids.append(job_id)
        reqs = extract_requirements(job["description_text"], [fact["title"] for fact in created_facts if fact["kind"] == "skill"])
        ctx.jobs.replace_requirements(job_id, reqs)
    from .matching import run_match

    for job_id in job_ids:
        run_match(ctx, job_id, force=True)
    mission = ctx.missions.create(
        type="application",
        title="Land a senior backend role",
        goal="Find a senior backend role in Tel Aviv and apply carefully.",
        success_criteria="3 strong roles shortlisted, 1 tailored application approved.",
        status="active",
        created_by="user",
        steps=[
            {"title": "Review the demo profile and target roles"},
            {"title": "Triage the demo matches and pick one"},
            {"title": "Tailor and validate the CV and cover letter"},
            {"title": "Approve the export", "owner": "human"},
            {"title": "Open the ATS page and submit", "owner": "human"},
            {"title": "Schedule a follow-up", "owner": "agent"},
        ],
    )
    app = ctx.applications.create(job_ids[0], "shortlisted")
    from . import tailoring

    tailored = tailoring.generate(ctx, job_ids[0], kinds=["cv"])
    document_id = str(tailored["documents"][0]["id"])
    ctx.missions.add_artifact(
        mission["id"],
        kind="document",
        entity_type="document",
        entity_id=document_id,
    )
    ctx.ops.save_brief(
        __import__("datetime").datetime.now(__import__("datetime").UTC).date().isoformat(),
        "## Today\n\n- **Acme Cloud** is the strongest demo match: Python, PostgreSQL, and distributed systems line up; Kubernetes is the honest gap.\n- Review the demo CV and cover letter, then approve the export.\n- One follow-up is due in the demo application.",
        {"demo": True, "job_ids": job_ids, "mission_id": mission["id"]},
    )
    run = ctx.agent.create_run(
        kind="daily_brief",
        goal="Daily demo brief",
        session_id="demo",
        model_provider="DeepSeek",
        model_name="deepseek-v4-flash",
        prompt_version="demo",
        mission_id=mission["id"],
    )
    ctx.agent.start_run(run["id"])
    ctx.agent.add_message(run["id"], role="assistant", content="Demo brief: Acme Cloud is the strongest match; Kubernetes is the gap.", visible=True)
    call = ctx.agent.start_tool_call(run["id"], "match_explain", {"job_id": job_ids[0]})
    ctx.agent.finish_tool_call(call["id"], status="ok", result={"demo": True}, citations=[{"type": "job", "id": job_ids[0]}])
    ctx.agent.finish_run(run["id"], status="succeeded", summary="Demo brief")
    ctx.missions.add_artifact(mission["id"], kind="brief", entity_type="brief", entity_id="demo")
    ctx.profile.mark_onboarding_complete()
    return {
        "facts": len(created_facts),
        "jobs": len(job_ids),
        "mission_id": mission["id"],
        "application_id": app["id"],
        "document_id": document_id,
        "run_id": run["id"],
    }
