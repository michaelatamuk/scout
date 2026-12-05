from __future__ import annotations

from pathlib import Path

from scout.application import tailoring
from scout.worker.runtime import WorkerRuntime


def test_cover_letter_has_no_rejected_claims(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    job_id = items[0]["id"]
    result = tailoring.generate(demo_ctx, job_id, kinds=["cover_letter"])
    document = result["documents"][0]
    assert document["content_md"]
    assert document["claims"]
    assert all(claim["validation"] != "rejected" for claim in document["claims"])


def test_pdf_export(demo_ctx) -> None:
    items, _total = demo_ctx.jobs.list_jobs()
    document = tailoring.generate(demo_ctx, items[0]["id"], kinds=["cv"])["documents"][0]
    result = tailoring.approve_export(demo_ctx, [document["id"]], formats=["pdf"])
    files = result["result"]["files"]
    assert files[0]["format"] == "pdf"
    assert Path(files[0]["path"]).exists()
    assert Path(files[0]["path"]).suffix == ".pdf"


def test_daily_token_budget_is_computed(demo_ctx) -> None:
    run = demo_ctx.agent.create_run(
        kind="chat",
        goal="budget test",
        session_id="budget",
        model_provider="DeepSeek",
        model_name="deepseek-v4-flash",
        prompt_version="1",
    )
    demo_ctx.agent.finish_run(run["id"], status="succeeded", token_input=30000, token_output=40000)
    assert demo_ctx.agent.tokens_today() >= 70000


def test_worker_does_not_start_agent_without_key(demo_ctx) -> None:
    worker = WorkerRuntime(demo_ctx, holder="no-key")
    assert worker._advance_missions() == []
