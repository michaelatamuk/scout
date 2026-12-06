from __future__ import annotations

import asyncio

from scout.agent.context import RunContext
from scout.agent.tools import build_tools
from scout.application import missions as mission_service


def test_mission_lifecycle(demo_ctx) -> None:
    mission = mission_service.create(
        demo_ctx,
        type="market_scan",
        title="Scan the market",
        goal="Find backend roles",
        priority=1,
    )
    assert mission["status"] == "active"
    assert mission["steps"]
    planned = mission_service.set_plan(
        demo_ctx,
        mission["id"],
        [{"title": "Scan", "owner": "agent"}, {"title": "Review", "owner": "human"}],
    )
    assert len(planned["steps"]) == 2
    completed = mission_service.complete_step(demo_ctx, mission["id"], planned["steps"][0]["id"], "done")
    assert completed["status"] == "done"
    assert mission_service.get(demo_ctx, mission["id"])["events"]


def test_tools_build_and_read(demo_ctx) -> None:
    run = demo_ctx.agent.create_run(
        kind="chat",
        goal="test",
        session_id="test",
        model_provider="DeepSeek",
        model_name="deepseek-v4-flash",
        prompt_version="1",
    )
    ctx = RunContext(app=demo_ctx, run_id=run["id"], kind="chat", goal="test")
    tools = {tool.card.name: tool for tool in build_tools(ctx)}
    assert "context_get" in tools
    assert "missions" in tools
    assert "documents_compose" in tools
    assert "jobs_search" in tools
    result = asyncio.run(tools["context_get"].invoke({}))
    assert result["ok"] is True
    missions = asyncio.run(tools["missions"].invoke({"action": "list"}))
    assert missions["ok"] is True
    assert missions["data"]


def test_mission_outcome_surfaces_the_last_answer(demo_ctx) -> None:
    mission = mission_service.create(
        demo_ctx,
        type="market_scan",
        title="Outcome test",
        goal="Return an answer.",
        created_by="user",
    )
    run = demo_ctx.agent.create_run(
        kind="mission_step",
        goal="test",
        mission_id=mission["id"],
        session_id="test",
        model_provider="DeepSeek",
        model_name="deepseek-v4-flash",
        prompt_version="1",
    )
    items, _total = demo_ctx.jobs.list_jobs()
    job_id = items[0]["id"]
    content = f"Three roles found. Primary: {job_id}"
    demo_ctx.agent.start_run(run["id"])
    demo_ctx.agent.add_message(run["id"], role="assistant", content=content, visible=True)
    demo_ctx.agent.finish_run(run["id"], status="succeeded", summary=content)
    detail = mission_service.get(demo_ctx, mission["id"])
    assert detail["outcome"]["content"] == content
    assert detail["outcome"]["run_id"] == run["id"]
    assert detail["outcome"]["jobs"][0]["id"] == job_id


def test_child_mission_is_linked_to_its_parent(demo_ctx) -> None:
    parent = mission_service.create(
        demo_ctx,
        type="market_scan",
        title="Parent",
        goal="Find roles.",
        created_by="user",
    )
    child = mission_service.create(
        demo_ctx,
        type="role_evaluation",
        title="Child",
        goal="Evaluate one role.",
        created_by="agent",
    )
    demo_ctx.missions.add_artifact(
        parent["id"],
        kind="child_mission",
        entity_type="mission",
        entity_id=child["id"],
    )
    detail = mission_service.get(demo_ctx, parent["id"])
    assert detail["links"][0]["id"] == child["id"]


def test_missions_tool_resolves_this_mission(demo_ctx) -> None:
    mission = mission_service.create(
        demo_ctx,
        type="market_scan",
        title="Resolve this",
        goal="Read the current mission.",
        created_by="user",
    )
    run = demo_ctx.agent.create_run(
        kind="mission_step",
        goal="test",
        mission_id=mission["id"],
        session_id="test",
        model_provider="DeepSeek",
        model_name="deepseek-v4-flash",
        prompt_version="1",
    )
    ctx = RunContext(
        app=demo_ctx,
        run_id=run["id"],
        kind="mission_step",
        goal="test",
        mission_id=mission["id"],
    )
    tools = {tool.card.name: tool for tool in build_tools(ctx)}
    result = asyncio.run(tools["missions"].invoke({"action": "get", "mission_id": "this"}))
    assert result["ok"] is True
    assert result["data"]["id"] == mission["id"]


def test_assisted_source_search_by_slug(demo_ctx) -> None:
    from scout.agent.context import RunContext
    from scout.agent.tools import build_tools

    run = demo_ctx.agent.create_run(
        kind="chat", goal="test", session_id="test", model_provider="DeepSeek", model_name="deepseek-v4-flash", prompt_version="1"
    )
    ctx = RunContext(app=demo_ctx, run_id=run["id"], kind="chat", goal="test")
    tools = {tool.card.name: tool for tool in build_tools(ctx)}
    result = asyncio.run(tools["sources"].invoke({"action": "search_link", "source_id": "alljobs", "query": "backend"}))
    assert result["ok"] is True
    assert "alljobs.co.il" in result["data"]["url"]


def test_application_plan_marks_human_submit_step(demo_ctx) -> None:
    mission = mission_service.create(
        demo_ctx,
        type="application",
        title="Apply test",
        goal="Prepare an application and stop before submission.",
        created_by="agent",
    )
    owners = [(step["title"], step["owner"]) for step in mission["steps"]]
    assert any(owner == "human" and "human" in title.lower() for title, owner in owners)


def test_mission_step_does_not_start_a_second_running_run(demo_ctx, monkeypatch) -> None:
    from scout.agent.service import AgentService

    mission = mission_service.create(
        demo_ctx,
        type="market_scan",
        title="One run at a time",
        goal="Scan once.",
        created_by="user",
    )
    service = AgentService(demo_ctx)
    monkeypatch.setattr(service, "start", lambda _run_id: None)
    first = service.mission_step(mission["id"])
    second = service.mission_step(mission["id"])
    assert second["id"] == first["id"]


def test_worker_once_with_demo(demo_ctx, monkeypatch) -> None:
    from scout.worker import runtime as worker_runtime

    monkeypatch.setattr(
        worker_runtime,
        "scan_all",
        lambda *_args, **_kwargs: {"ok": True, "created": 0, "jobs": 0},
    )
    worker = worker_runtime.WorkerRuntime(demo_ctx, holder="test-worker")
    result = worker.run_once()
    assert result["ok"] is True
