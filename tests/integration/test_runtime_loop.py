from __future__ import annotations

from scout.agent.service import AgentService
from scout.worker.runtime import WorkerRuntime


def test_api_and_worker_share_one_agent_loop(demo_ctx) -> None:
    api = AgentService(demo_ctx)
    worker = WorkerRuntime(demo_ctx, holder="loop-test")
    assert api.runtime._loop is worker.agents.runtime._loop
    assert not api.runtime._loop.is_closed()
