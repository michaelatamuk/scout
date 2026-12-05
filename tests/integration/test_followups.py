from __future__ import annotations

from scout.application import applications, matching, tailoring
from scout.worker.runtime import WorkerRuntime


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
