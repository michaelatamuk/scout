from __future__ import annotations

from scout.application import applications, interviews, offers, review
from scout.domain.clock import plus_days, utc_now, week_key


def test_weekly_review_summarizes_the_pipeline(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    application = applications.create(demo_ctx, items[0]["id"])
    applications.add_followup(demo_ctx, application["id"], utc_now(), note="Nudge the recruiter")
    interview = interviews.create(
        demo_ctx,
        job_id=items[0]["id"],
        stage="technical",
        scheduled_at=plus_days(None, 5),
    )
    interviews.build_study_plan(demo_ctx, interview["id"])
    offers.create(demo_ctx, {"company": "Acme", "title": "Backend", "base_salary": 30000})

    plan = review.build(demo_ctx)
    assert plan["week_start"] == week_key()
    assert "Pipeline" in plan["summary"]
    kinds = {item["kind"] for item in plan["priorities"]}
    assert {"follow_up", "interview", "study", "offer"} <= kinds
    current = review.current(demo_ctx)
    assert current["week_start"] == plan["week_start"]
