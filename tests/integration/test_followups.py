from __future__ import annotations

from pathlib import Path

from scout.application import (
    applications,
    email,
    interviews,
    learning,
    matching,
    research,
    tailoring,
)
from scout.worker.runtime import WorkerRuntime


def test_application_package_has_answers_and_checklist(demo_ctx) -> None:
    application = demo_ctx.applications.list_applications()[0]
    result = applications.package(demo_ctx, application["id"])
    assert result["job"]["title"]
    assert result["answers"]
    assert result["checklist"]
    assert any("salary" in item["question"].lower() for item in result["answers"])


def test_draft_followup_stores_grounded_draft(demo_ctx) -> None:
    application = demo_ctx.applications.list_applications()[0]
    result = applications.draft_followup(demo_ctx, application["id"])
    assert "Subject:" in result["draft"]
    assert "AppsFlyer" in result["draft"] or "Acme" in result["draft"]
    assert result["followup"]["note"] == result["draft"]


def test_feedback_is_recorded(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    job_id = items[0]["id"]
    result = matching.feedback(demo_ctx, job_id, "good", ["skills", "location"], "Looks right")
    assert result
    job = demo_ctx.jobs.get_job(job_id)
    assert job is not None


def test_model_cover_letter_falls_back_without_key(demo_ctx, monkeypatch) -> None:
    monkeypatch.delenv("SCOUT_LLM_API_KEY", raising=False)
    items, _total = demo_ctx.jobs.list_jobs()
    result = tailoring.generate(demo_ctx, items[0]["id"], kinds=["cover_letter"], use_model=True)
    document = result["documents"][0]
    assert document["claims"]
    assert all(claim["validation"] != "rejected" for claim in document["claims"])


def test_worker_skips_until_onboarding_is_done(ctx) -> None:
    worker = WorkerRuntime(ctx, holder="onboarding-guard")
    assert worker.run_once()["skipped"] == "onboarding"


def test_outcome_mission_is_proposed_for_closed_application(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    job_id = items[1]["id"]
    demo_ctx.applications.create(job_id, "rejected")
    worker = WorkerRuntime(demo_ctx, holder="outcome")
    result = worker._outcome_missions()
    assert result
    assert result[0]["kind"] == "outcome_learning"


def test_interview_study_plan_and_progress(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    interview = interviews.create(demo_ctx, job_id=items[0]["id"], stage="technical")
    result = interviews.build_study_plan(demo_ctx, interview["id"])
    assert result["study"]
    first = result["study"][0]
    updated = interviews.update_study_topic(
        demo_ctx, first["id"], status="confident", confidence=90
    )
    assert updated["status"] == "confident"
    assert updated["confidence"] == 90
    assert updated["next_review_at"]
    rebuilt = interviews.build_study_plan(demo_ctx, interview["id"])
    same = [item for item in rebuilt["study"] if item["title"] == first["title"]][0]
    assert same["status"] == "confident"
    assert same["confidence"] == 90
    reviewed = interviews.review_study_topic(demo_ctx, same["id"], "easy")
    assert reviewed["review"]["result"] == "easy"
    assert reviewed["status"] == "confident"
    assert reviewed["reviews"][0]["result"] == "easy"


def test_interview_prepare_builds_study_plan(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    interview = interviews.create(demo_ctx, job_id=items[0]["id"], stage="screen")
    result = interviews.prepare(demo_ctx, interview["id"])
    assert result["study"]
    assert result["questions"]


def test_interview_debrief_schedules_thank_you(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    application = applications.create(demo_ctx, items[0]["id"])
    interview = interviews.create(
        demo_ctx,
        application_id=application["id"],
        job_id=items[0]["id"],
        stage="onsite",
    )
    interviews.debrief(demo_ctx, interview["id"], went_well="Good conversation")
    followups = demo_ctx.applications.followups(application["id"])
    assert any(item["kind"] == "thank_you" for item in followups)


def test_interview_debrief_and_thank_you(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    interview = interviews.create(demo_ctx, job_id=items[0]["id"], stage="technical")
    result = interviews.debrief(
        demo_ctx,
        interview["id"],
        went_well="Explained the migration",
        went_poorly="Kafka consumer lag",
        questions=["How do you tune a query?"],
        next_step="Study Kafka",
    )
    assert result["status"] == "completed"
    assert result["debriefs"]
    assert any("query" in item["title"].lower() for item in result["study"])
    draft = interviews.thank_you_draft(demo_ctx, interview["id"])
    assert draft["subject"].startswith("Thank you")
    assert draft["body"].startswith("Hi")


def test_interview_calendar_export(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    interview = interviews.create(
        demo_ctx,
        job_id=items[0]["id"],
        stage="technical",
        scheduled_at="2026-12-10T10:00:00+00:00",
    )
    ics = interviews.calendar_ics(demo_ctx, interview["id"])
    assert "BEGIN:VCALENDAR" in ics
    assert "DTSTART:20261210T100000Z" in ics
    assert "END:VEVENT" in ics


def test_model_interview_prep_falls_back_without_key(demo_ctx, monkeypatch) -> None:
    monkeypatch.delenv("SCOUT_LLM_API_KEY", raising=False)
    items, _total = demo_ctx.jobs.list_jobs()
    interview = interviews.create(demo_ctx, job_id=items[0]["id"], stage="technical")
    result = interviews.prepare(demo_ctx, interview["id"], use_model=True)
    assert result["questions"]


def test_company_research_builds_cited_brief(demo_ctx) -> None:
    class FakeHttp:
        def get_json(self, url, params=None):
            if "wikipedia" in url:
                return {
                    "extract": "Acme Cloud builds cloud tools.",
                    "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Acme_Cloud"}},
                }
            return {"hits": [{"title": "Acme launches X", "url": "https://news.example/x", "created_at": "2026-12-01T00:00:00Z"}]}

    items, _total = demo_ctx.jobs.list_jobs()
    result = research.build(demo_ctx, items[0]["id"], http=FakeHttp())
    assert "Acme Cloud builds cloud tools." in result["content_md"]
    assert "Recent public discussion" in result["content_md"]
    assert result["sources"]


def test_learning_summary_shape(demo_ctx) -> None:
    result = learning.summary(demo_ctx)
    assert "feedback" in result
    assert "applications" in result
    assert "funnel" in result
    assert "response_rate" in result["funnel"]
    assert "sources" in result
    assert "suggestions" in result


def test_email_goes_to_local_outbox(demo_ctx) -> None:
    result = email.send(
        demo_ctx,
        to_address="recruiter@example.test",
        subject="Following up",
        body="Hello, I wanted to follow up on my application.",
    )
    assert result["status"] == "outbox"
    assert Path(result["path"]).exists()
    assert demo_ctx.ops.list_emails()[0]["id"] == result["id"]
