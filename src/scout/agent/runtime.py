"""openjiuwen runtime adapter: build the agent, run it, stream, interrupt, resume."""

from __future__ import annotations

import asyncio
import contextlib
import json
import threading
from dataclasses import dataclass
from typing import Any

from ..application.context import Context
from ..application.missions import mission_prompt
from ..config import Settings
from ..domain.errors import ConfigError, NotFound, StateError
from ..log import get
from .context import RunContext
from .prompts import SYSTEM_PROMPT, goal_prompt
from .tools import OUTBOUND_TOOLS, build_tools

log = get("agent")

SKILLS_DIR = __import__("pathlib").Path(__file__).resolve().parent / "skills"

_AGENT_LOOP: asyncio.AbstractEventLoop | None = None
_AGENT_LOOP_THREAD: threading.Thread | None = None
_AGENT_LOOP_GUARD = threading.Lock()


def _shared_agent_loop() -> asyncio.AbstractEventLoop:
    """One event loop per process.

    openjiuwen keeps a process-wide runner and model client. If the API and the
    worker build their own loops, an async primitive created on one loop is
    reused on another and the model call fails with "bound to a different event
    loop". Every runtime must submit work to the same loop.
    """
    global _AGENT_LOOP, _AGENT_LOOP_THREAD
    with _AGENT_LOOP_GUARD:
        if _AGENT_LOOP is None or _AGENT_LOOP.is_closed():
            loop = asyncio.new_event_loop()
            thread = threading.Thread(
                target=loop.run_forever,
                name="scout-agent-loop",
                daemon=True,
            )
            thread.start()
            _AGENT_LOOP = loop
            _AGENT_LOOP_THREAD = thread
        return _AGENT_LOOP


@dataclass
class RuntimeResult:
    run_id: str
    status: str
    output: str = ""
    interrupt: dict[str, Any] | None = None


class OpenJiuwenRuntime:
    """One agent per run; tools are rebuilt with the run's context."""

    def __init__(self, app: Context, settings: Settings | None = None) -> None:
        self.app = app
        self.settings = settings or app.settings
        self._agents: dict[str, Any] = {}
        self._advancing: set[str] = set()
        self._lock = threading.RLock()
        self._loop = _shared_agent_loop()

    def _submit(self, coro: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def run_sync(self, run_id: str) -> Any:
        return self._submit(self.start(run_id)).result(timeout=self.settings.agent_timeout_seconds + 30)

    def resume_sync(self, run_id: str, interrupt_id: str, response: dict[str, Any]) -> Any:
        return self._submit(self.resume(run_id, interrupt_id, response)).result(
            timeout=self.settings.agent_timeout_seconds + 30
        )

    # -- model config ----------------------------------------------------
    def _model_config(self) -> dict[str, str]:
        provider = self.settings.ai_provider or "DeepSeek"
        if provider == "rules":
            provider = "DeepSeek"
        key = self.app.secret_value("llm_api_key")
        if not key:
            raise ConfigError(
                "No model API key configured. Add it in Settings (secret llm_api_key) or set SCOUT_LLM_API_KEY."
            )
        base = self.settings.ai_base_url or "https://api.deepseek.com"
        model = self.settings.ai_model or "deepseek-v4-flash"
        return {"provider": provider, "api_key": key, "api_base": base, "model": model}

    # -- build -----------------------------------------------------------
    async def _build(self, run: dict[str, Any], run_ctx: RunContext) -> Any:
        from openjiuwen.core.runner import Runner
        from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig
        from openjiuwen.core.single_agent.rail.base import AgentRail
        from openjiuwen.harness.rails import AskUserRail, ConfirmInterruptRail

        class _UsageRail(AgentRail):
            """Sum usage across every model call in one agent run."""

            def __init__(self) -> None:
                self.input_tokens = 0
                self.output_tokens = 0

            async def after_model_call(self, ctx: Any) -> None:
                response = getattr(ctx.inputs, "response", None)
                usage = getattr(response, "usage_metadata", None)
                if usage is None:
                    return
                self.input_tokens += int(getattr(usage, "input_tokens", 0) or 0)
                self.output_tokens += int(getattr(usage, "output_tokens", 0) or 0)

        model = self._model_config()
        agent = ReActAgent(
            card=AgentCard(
                id=f"scout-{run['id'][-10:]}",
                name="Scout",
                description="A private, evidence-backed personal career operator.",
            )
        )
        config = (
            ReActAgentConfig()
            .configure_model_client(
                provider=model["provider"],
                api_key=model["api_key"],
                api_base=model["api_base"],
                model_name=model["model"],
                verify_ssl=True,
            )
            .configure_prompt_template([{"role": "system", "content": SYSTEM_PROMPT}])
            .configure_max_iterations(self.settings.agent_max_iterations)
        )
        # Do not let one stalled provider connection hold the shared loop for
        # the library default of six minutes. These are HTTP/stream limits, not
        # the whole-run limit, which stays at agent_timeout_seconds.
        model_config = getattr(config, "model_client_config", None)
        if model_config is not None:
            model_config.timeout = min(120.0, float(self.settings.agent_timeout_seconds))
            model_config.stream_first_chunk_timeout = 90.0
            model_config.stream_idle_timeout = 45.0
        agent.configure(config)
        for tool in build_tools(run_ctx):
            Runner.resource_mgr.add_tool(tool)
            agent.ability_manager.add(tool.card)
        usage_rail = _UsageRail()
        agent._scout_usage = usage_rail
        await agent.register_rail(ConfirmInterruptRail(tool_names=sorted(OUTBOUND_TOOLS)))
        await agent.register_rail(AskUserRail())
        await agent.register_rail(usage_rail)
        with self._lock:
            self._agents[run["id"]] = agent
        return agent

    def _prompt(self, run: dict[str, Any]) -> str:
        kind = str(run.get("kind") or "chat")
        mission_text = ""
        if run.get("mission_id"):
            mission = self.app.missions.get(str(run["mission_id"]))
            if mission:
                from ..application.missions import mission_prompt

                step = self.app.missions.next_action(str(run["mission_id"]))
                mission_text = mission_prompt(mission, step, self.app)
        if kind == "daily_brief":
            from ..application.missions import chief_of_staff_prompt

            return chief_of_staff_prompt(self.app)
        return goal_prompt(kind, goal=str(run.get("goal") or ""), mission=mission_text)

    # -- run -------------------------------------------------------------
    async def start(self, run_id: str) -> RuntimeResult:
        run = self.app.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        if self.app.agent.tokens_today() >= self.settings.agent_daily_token_budget:
            self.app.agent.finish_run(
                run_id,
                status="budget_exceeded",
                error="The daily token budget is exhausted. Raise it in Settings or continue tomorrow.",
            )
            self.app.agent.add_message(
                run_id,
                role="assistant",
                content="I stopped because today's token budget is exhausted. Nothing was sent.",
                visible=True,
            )
            return RuntimeResult(run_id=run_id, status="budget_exceeded", output="budget exhausted")
        self.app.agent.start_run(run_id)
        self.app.agent.add_message(run_id, role="user", content=str(run.get("goal") or ""))
        run_ctx = RunContext(
            app=self.app,
            run_id=run_id,
            kind=str(run.get("kind") or "chat"),
            goal=str(run.get("goal") or ""),
            mission_id=str(run.get("mission_id") or ""),
            max_tool_calls=self.settings.agent_max_tool_calls,
        )
        try:
            agent = await self._build(run, run_ctx)
            prompt = self._prompt(run)
            result = await asyncio.wait_for(
                agent.invoke({"query": prompt, "conversation_id": run_id}),
                timeout=self.settings.agent_timeout_seconds,
            )
            return self._handle_result(run_id, result)
        except TimeoutError:
            self.app.agent.finish_run(run_id, status="failed", error="Agent run timed out")
            self.app.agent.add_message(run_id, role="assistant", content="The agent run timed out.", visible=True)
            return RuntimeResult(run_id=run_id, status="failed", output="timed out")
        except Exception as exc:
            message = str(exc)[:1000]
            log.exception("agent run %s failed: %s", run_id, message)
            self.app.agent.finish_run(run_id, status="failed", error=message)
            self.app.agent.add_message(
                run_id, role="assistant", content=f"The agent could not complete this run: {message}", visible=True
            )
            return RuntimeResult(run_id=run_id, status="failed", output=message)

    def _handle_result(self, run_id: str, result: Any) -> RuntimeResult:
        if not isinstance(result, dict):
            result = {"output": str(result)}
        run = self.app.agent.get_run(run_id) or {}
        mission_id = str(run.get("mission_id") or "")
        result_type = str(result.get("result_type") or "")
        if result_type == "interrupt":
            states = result.get("state") or []
            payload = _serialize(states)
            kind = "question" if "ask_user" in json.dumps(payload, ensure_ascii=False) else "approval"
            interrupt = self.app.agent.create_interrupt(
                run_id,
                tool_call_id=_first_tool_call_id(payload),
                kind=kind,
                payload={"states": payload, "raw_type": "interrupt"},
            )
            self.app.agent.set_status(run_id, "waiting")
            self.app.agent.add_message(
                run_id,
                role="assistant",
                content="I need your decision before I continue. Review the paused action.",
                visible=True,
            )
            if mission_id:
                self.app.missions.update(mission_id, {"status": "waiting"})
                for step in self.app.missions.steps(mission_id):
                    if step.get("status") == "running" and str(step.get("agent_run_id") or "") == run_id:
                        self.app.missions.update_step(str(step["id"]), {"status": "waiting"})
            return RuntimeResult(run_id=run_id, status="waiting", interrupt=interrupt)
        output = str(result.get("output") or result.get("content") or result.get("message") or "")
        usage = result.get("usage_metadata") or result.get("usage") or {}
        token_input = token_output = 0
        if isinstance(usage, dict):
            token_input = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
            token_output = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
        with self._lock:
            agent = self._agents.get(run_id)
        usage_rail = getattr(agent, "_scout_usage", None) if agent is not None else None
        if usage_rail is not None:
            token_input = max(token_input, int(getattr(usage_rail, "input_tokens", 0) or 0))
            token_output = max(token_output, int(getattr(usage_rail, "output_tokens", 0) or 0))
        self.app.agent.add_message(run_id, role="assistant", content=output, visible=True)
        self.app.agent.finish_run(
            run_id,
            status="succeeded",
            summary=output,
            token_input=token_input,
            token_output=token_output,
        )
        if mission_id:
            self.app.missions.update(mission_id, {"status": "active"})
            for step in self.app.missions.steps(mission_id):
                if (
                    step.get("status") in {"running", "waiting"}
                    and str(step.get("agent_run_id") or "") == run_id
                    and step.get("owner") == "agent"
                ):
                    self.app.missions.update_step(str(step["id"]), {"status": "done", "output": {"summary": output[:2000]}})
                    self.app.missions.add_event(mission_id, "step.completed", f"Completed: {step.get('title')}", agent_run_id=run_id)
        if mission_id and str(run.get("kind") or "") == "mission_step":
            remaining = [
                step
                for step in self.app.missions.steps(mission_id)
                if str(step.get("status") or "") in {"pending", "running", "waiting"}
            ]
            if not remaining:
                mission = self.app.missions.get(mission_id) or {}
                if mission.get("status") != "done":
                    self.app.missions.update(mission_id, {"status": "done"})
                    self.app.missions.add_event(mission_id, "mission.completed", "All steps completed")
            else:
                self._advance_mission(mission_id)
        return RuntimeResult(run_id=run_id, status="succeeded", output=output)

    def _advance_mission(self, mission_id: str) -> None:
        """Start the next safe agent step after a successful mission step.

        The chain stops at a human-owned step, a waiting/blocked mission, a
        running run, or a per-mission cap. This is what makes the mission feel
        agent-owned instead of a queue of buttons.
        """
        if mission_id in self._advancing:
            return
        mission = self.app.missions.get(mission_id)
        if not mission or mission.get("status") in {"done", "abandoned", "blocked", "waiting"}:
            return
        runs = mission.get("runs") or []
        if any(str(item.get("status") or "") in {"queued", "running", "waiting"} for item in runs):
            return
        step = self.app.missions.next_action(mission_id)
        if step is None:
            self.app.missions.update(mission_id, {"status": "done"})
            self.app.missions.add_event(mission_id, "mission.completed", "All steps completed")
            return
        if str(step.get("owner") or "agent") != "agent":
            return
        if sum(1 for item in runs if str(item.get("kind") or "") == "mission_step") >= 6:
            return
        self._advancing.add(mission_id)
        try:
            provider = self.settings.ai_provider if self.settings.ai_provider != "rules" else "DeepSeek"
            run = self.app.agent.create_run(
                kind="mission_step",
                goal=mission_prompt(mission, step, self.app),
                mission_id=mission_id,
                trigger="agent",
                session_id="mission_step",
                model_provider=provider,
                model_name=self.settings.ai_model or "deepseek-v4-flash",
                prompt_version=self.settings.prompt_version,
            )
            self.app.missions.update_step(
                str(step["id"]), {"status": "running", "agent_run_id": str(run["id"])}
            )
            self.app.missions.add_event(
                mission_id,
                "step.started",
                f"Agent started: {step.get('title')}",
                agent_run_id=str(run["id"]),
            )
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                self.start_background(str(run["id"]))
            else:
                loop.create_task(self.start(str(run["id"])))
        finally:
            self._advancing.discard(mission_id)

    async def resume(self, run_id: str, interrupt_id: str, response: dict[str, Any]) -> RuntimeResult:
        from openjiuwen.core.session.interaction.interactive_input import InteractiveInput

        run = self.app.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        interrupt = self.app.agent.get_interrupt(interrupt_id)
        if interrupt is None or interrupt.get("status") != "open":
            raise StateError("The interrupt is not open.")
        tool_call_id = _first_tool_call_id(interrupt.get("payload") or {})
        with self._lock:
            agent = self._agents.get(run_id)
        if agent is None:
            raise StateError("The agent session is no longer in memory; re-run the mission.")
        interactive = InteractiveInput()
        if tool_call_id:
            interactive.update(tool_call_id, response)
        else:
            interactive = InteractiveInput(response)
        try:
            self.app.agent.set_status(run_id, "running")
            self.app.agent.resolve_interrupt(interrupt_id, response)
            result = await asyncio.wait_for(
                agent.invoke({"query": interactive, "conversation_id": run_id}),
                timeout=self.settings.agent_timeout_seconds,
            )
            return self._handle_result(run_id, result)
        except Exception as exc:
            message = str(exc)[:1000]
            self.app.agent.finish_run(run_id, status="failed", error=message)
            self.app.agent.add_message(run_id, role="assistant", content=f"Resume failed: {message}", visible=True)
            return RuntimeResult(run_id=run_id, status="failed", output=message)

    def cancel(self, run_id: str) -> None:
        with self._lock:
            agent = self._agents.get(run_id)
        # openjiuwen cancellation is session-scoped; mark and stop future resume.
        self.app.agent.set_status(run_id, "cancelled")
        self.app.agent.finish_run(run_id, status="cancelled", summary="Cancelled by user")
        if agent is not None:
            with contextlib.suppress(Exception):
                agent._scout_cancelled = True

    # -- background ------------------------------------------------------
    def start_background(self, run_id: str) -> None:
        self._submit(self.start(run_id))

    def resume_background(self, run_id: str, interrupt_id: str, response: dict[str, Any]) -> None:
        self._submit(self.resume(run_id, interrupt_id, response))


def _serialize(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(key): _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    if hasattr(value, "model_dump"):
        try:
            return _serialize(value.model_dump(mode="json"))
        except Exception:
            pass
    if hasattr(value, "dict"):
        try:
            return _serialize(value.dict())
        except Exception:
            pass
    if hasattr(value, "__dict__"):
        return _serialize(vars(value))
    return str(value)


def _first_tool_call_id(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in ("tool_call_id", "id"):
            if payload.get(key):
                return str(payload[key])
        for value in payload.values():
            found = _first_tool_call_id(value)
            if found:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = _first_tool_call_id(value)
            if found:
                return found
    return ""
