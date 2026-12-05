# 06 — Agent runtime design (openjiuwen)

**Status:** v2 plan
**Runtime:** openjiuwen 0.1.21 (`ReActAgent` + `Runner`)
**Model:** DeepSeek first; provider-agnostic
**Python:** 3.12/3.13 (openjiuwen requires `>=3.11,<3.14`)

## 1. Why `ReActAgent`, not `DeepAgent` or Claude Agent SDK

- `ReActAgent` is a general tool-calling loop: thought → action → observation. It fits a career operator that must query, explain, draft, ask, and propose.
- openjiuwen `DeepAgent`/harness is oriented toward coding workspaces, files, worktrees, and shell. Scout deliberately has no shell/file tools; using a coding harness would add blast radius and complexity.
- Claude Agent SDK is a coding-agent harness around Claude Code; DeepSeek is not its native model, and Scout's domain is not repository editing.
- openjiuwen can still wrap Claude Code as a harness provider later, or add specialist subagents with `AgentTeams`.

## 2. Runtime primitives

| Need | openjiuwen primitive |
|---|---|
| Agent identity | `AgentCard(id, name, description)` |
| Model + prompt + iterations | `ReActAgentConfig` (`configure_model_client`, `configure_prompt_template`, `configure_max_iterations`, `configure_context_engine`) |
| Tools | `LocalFunction(ToolCard(...), func)` or `@tool`; register via `Runner.resource_mgr.add_tool` and `agent.ability_manager.add(tool.card)` |
| Skills | `SkillUseRail(skills_dir=..., skill_mode="auto_list", include_tools=False)` |
| Approval pauses | `ConfirmInterruptRail(tool_names=[...])` |
| Missing info | `AskUserRail()` |
| Execution | `Runner.run_agent(...)` or `agent.invoke(...)` / `agent.stream(...)` |
| Streaming | `agent.stream(..., stream_modes=[...])`; map `OutputSchema`/custom events to SSE |
| Interrupt/resume | `result_type == "interrupt"`, `InteractiveInput`, `Runner.run_agent` again |
| Tracing | openjiuwen callbacks/tracing + Scout's `agent_runs`/`agent_tool_calls` |

## 3. Model configuration

```python
from openjiuwen.core.foundation.llm import ModelClientConfig, ModelRequestConfig
from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig

agent = ReActAgent(card=AgentCard(id="scout", name="Scout", description="..."))
cfg = (
    ReActAgentConfig()
    .configure_model_client(
        provider=settings.model_provider,      # "DeepSeek"
        api_key=ctx.secret_value("llm_api_key"),
        api_base=settings.model_base_url,      # https://api.deepseek.com
        model_name=settings.model_name,        # deepseek-chat-class tool model
        verify_ssl=True,
    )
    .configure_prompt_template([{"role": "system", "content": system_prompt}])
    .configure_max_iterations(settings.agent_max_iterations)
)
agent.configure(cfg)
```

Rules:

- Default `provider=DeepSeek`, `api_mode=chat_completions`.
- Use a DeepSeek model that supports tool calling. Do not use a reasoner-only model for the agent loop unless its tool-calling support is verified.
- API key from encrypted store/env; never prompt/log/export.
- Base URL validated with the SSRF guard; HTTPS required except localhost.
- `verify_ssl=True` by default.
- Model/temperature:
  - tool selection: temperature 0.1–0.3;
  - drafting: temperature 0.3–0.5;
  - never >0.7 for tool loops.
- Token budget: input+output per run; daily budget; stop cleanly.
- Timeout: per model call and per run.
- A model failure does not silently fall back to a deterministic "agent"; the run fails with a trace and the UI offers retry/manual tools.

## 4. Agent construction per run

The agent is stateless at the class level but bound to a `RunContext`:

```python
@dataclass
class RunContext:
    run_id: str
    kind: str
    actor: str
    db: Database
    settings: Settings
    repos: Repositories
    budget: Budget
    cancel: CancelToken
    trace: TraceWriter
```

`build_agent(ctx)`:

1. Build tools as `LocalFunction` instances whose closures capture `RunContext`.
2. Register each tool with `Runner.resource_mgr.add_tool` and `agent.ability_manager.add(tool.card)`.
3. Register `SkillUseRail` for `resources/skills/`.
4. Register `ConfirmInterruptRail` for outbound tools.
5. Register `AskUserRail`.
6. Configure model, prompt, max iterations, context engine.
7. Return the agent.

Tools are rebuilt per run so they cannot leak state between runs/users. Tool cards are stable; schemas are versioned.

## 5. Run lifecycle

```text
POST /agent/runs or worker goal
  → create agent_run(status=queued)
  → acquire run lock (one active run per session/goal)
  → build context + agent
  → Runner.run_agent(agent, inputs={"query": goal, "conversation_id": run_id})
      → model thinks
      → tool call → wrapper validates + traces → result
      → repeat until final answer/interrupt/budget/cancel
  → persist final message, usage, summary, status
  → if interrupt: persist interrupt, status=waiting, return to UI
  → UI resolves → InteractiveInput → Runner.run_agent resumes
  → artifacts linked; audit
```

Statuses: `queued`, `running`, `waiting`, `succeeded`, `failed`, `cancelled`, `budget_exceeded`.

Interrupts:

- `ConfirmInterruptRail` intercepts outbound tools; the tool is not executed until approved.
- `AskUserRail` captures missing information; the run resumes with answers.
- Persist the openjiuwen interrupt payload and our own `agent_interrupts` row.
- The UI resume endpoint constructs `InteractiveInput` and calls `Runner.run_agent` with the same session/run.

## 6. Sessions and concurrency

- `session_id = run_id` for a run; openjiuwen sessions provide checkpoint/interrupt/resume.
- **Missions:** a mission has a stable `mission_id`; runs are `mission_step` or `chat`. The agent reads mission plan/artifacts via tools, executes safe steps, and proposes next steps. Each run stores `mission_id`.
- **Chief-of-staff run:** once daily (and after downtime), reads missions/approvals/follow-ups/interviews/source health, updates the career plan, executes the next safe step of active missions within budget, creates approvals/questions, publishes Today.
- **Mission worker:** before each run, selects due safe steps; outbound steps are never auto-executed; a waiting approval pauses the mission.
- One active run per `(goal_key, session)`; a second request returns 409 or joins as a follow-up.
- Worker runs use a separate lease; the web can show them.
- Cancellation sets a token checked between tool calls and model calls; a tool already executing is allowed to finish or abort safely.
- On restart, `queued/running` runs without a live session are reconciled to `failed` with a reason; a `waiting` interrupt can be resumed if the runtime session is recoverable, otherwise the user is asked to re-run.

## 7. Prompt assembly

System prompt sections (versioned):

1. Identity: "You are Scout, a private career operator."
2. User context: profile/preferences/constraints summary, current date/timezone, source pack.
3. Tool rules: use tools for facts; never invent; cite; ask when missing; stop at approvals.
4. Approval policy: outbound actions require human approval; `ConfirmInterruptRail` is authoritative.
5. Compliance: assisted sources; no scraping; no LinkedIn/Indeed fetch; no auto-apply.
6. Evidence: every factual claim cites a tool result/fact/job quote; distinguish user facts from job claims.
7. Language/tone: concise, direct; Hebrew/English content; no anthropomorphism.
8. Budget/error: stop and report; do not loop.
9. Skills: lazy-loaded skill descriptions (via `SkillUseRail`).

Per-run goal prompt: kind, objective, constraints, expected output, success criteria, current context.

Prompt version stored on `agent_runs.prompt_version`; prompt changes are testable artifacts.

## 8. Streaming contract

Map openjiuwen stream events to Scout events:

| Event | Data |
|---|---|
| `run.started` | run_id, kind, model |
| `message.delta` | text delta |
| `message.final` | full assistant message |
| `tool.started` | tool name, call id, sanitized args |
| `tool.finished` | status, bounded result summary, citations |
| `approval.required` | interrupt id, tool, preview, payload hash, risks |
| `question.required` | questions/options |
| `run.waiting` | interrupt summary |
| `run.finished` | status, usage, artifacts |
| `run.failed` | code, message, trace link |

SSE with `Last-Event-ID` replay; heartbeat; no raw private reasoning.

## 9. Budgets and safety

- Max iterations default 12; max tool calls 20; max wall clock 5 min for chat, 15 min for background.
- Token budget per run and per day; a warning at 80%; hard stop at 100%.
- Tool result truncation; no giant job descriptions to the model (summaries + relevant quotes).
- A tool error is returned to the agent as a structured observation; the agent may retry once with a different input, not loop.
- Any write tool is audited; outbound tools are approval-gated.
- No shell, code execution, file read/write, or browser tools.

## 10. Failure modes

| Failure | Behaviour |
|---|---|
| DeepSeek 401/403 | Run fails with `model_auth`; Settings link; no retry storm. |
| DeepSeek 429/5xx | Bounded retry with backoff; then fail with partial trace. |
| Tool schema mismatch | Tool call rejected; agent sees error; retry with valid args; run can continue. |
| Model never calls a tool | Agent may answer conversationally; factual claims still must be validated; UI flags "no tool evidence". |
| Invalid claim after rewrite | Validator rejects; agent revises or falls back to composer; approval blocked. |
| Interrupt lost | Run stays `waiting`; UI can re-open; no side effect. |
| Worker crash | Lease expires; reconcile; catch up; no duplicate outbound. |
| Budget exceeded | Stop; persist partial; user can narrow/raise. |
| openjiuwen import/version mismatch | `scout doctor` fails with exact install hint; no silent degradation. |

## 11. Module layout

```text
src/scout/agent/
  __init__.py
  runtime.py            # build agent, run, stream, interrupt/resume
  context.py            # RunContext, budgets, cancel
  factory.py            # openjiuwen agent/tool construction
  config.py             # model/prompt/budget settings
  prompts/
    system.md
    goals/*.md
  tools/
    __init__.py registry.py context.py sources.py jobs.py matching.py
    facts.py documents.py approvals.py applications.py interviews.py briefs.py
  skills/
    daily-brief/SKILL.md
    job-triage/SKILL.md
    tailoring/SKILL.md
    cover-letter/SKILL.md
    source-repair/SKILL.md
    interview-coach/SKILL.md
    follow-up/SKILL.md
  rails.py              # ConfirmInterruptRail/AskUserRail wiring
  trace.py              # agent_runs/messages/tool_calls/artifacts
  streaming.py          # openjiuwen stream -> Scout SSE events
```

Deterministic code remains under `domain/` and `application/` and is called **only through tools** by the agent. The web/CLI may call deterministic services directly for manual screens and tool-backed shortcuts, but the agent is the primary operator.

## 12. Runtime acceptance

1. `scout doctor` verifies `openjiuwen` import/version, Python <3.14, model config, tool registry, skills, rails, DB.
2. A scripted runtime (fake model) completes a daily brief and a chat run in tests.
3. A real DeepSeek smoke test (gated, manual) calls one tool and returns a grounded answer.
4. An outbound tool call produces an interrupt and does not execute until resumed.
5. A run that exceeds budget stops with a trace and no side effect.
6. The same tool schemas work with Claude/OpenAI by changing model config.
