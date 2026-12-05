# 09 — API specification (agentic)

**Status:** v2 plan
**Base:** resource endpoints in `../08-api-spec.md` remain. This adds agent runs, streaming, interrupts, and tool/trace surfaces.

## 1. Conventions

- Base `/api`; JSON; errors `{"error":{"code","message","details"}}`.
- Mutations require `X-Scout-Client: web` or bearer.
- Every agent run has a `run_id`; every tool call/interrupt is addressable.
- SSE for streaming; `Last-Event-ID` replay; heartbeat.
- Idempotency keys for run creation and interrupt resolution.
- No endpoint returns secrets or raw private reasoning.

## 2. Create and run

### `GET /api/missions?status=&type=`

List missions with goal, status, priority, next review, active run, step counts, pending approvals.

### `POST /api/missions`

```json
{"type":"application","title":"Land a senior backend role","goal":"...","success_criteria":"...","priority":1}
```

Creates a mission and optionally starts the first agent run. The agent can also create/propose missions.

### `GET /api/missions/{id}`

Mission detail: goal, plan/steps, events, runs, artifacts, approvals, next action, agent thread.

### `PATCH /api/missions/{id}`

Update status (`active|paused|waiting|blocked|done|abandoned`), priority, next_review_at, constraints. Audit.

### `POST /api/missions/{id}/run`

Start a `mission_step` agent run for the mission. Body may include `step_id` or `goal`. Returns run/stream.

### `POST /api/missions/{id}/steps/{step_id}/complete`

Human marks a step complete (e.g., submitted the ATS form). Agent records it.

### `POST /api/agent/runs`

```json
{
  "kind": "chat",
  "goal": "Find backend roles in Tel Aviv, hybrid, >= 40k ILS, explain the top 3.",
  "context": {"job_id": null, "application_id": null, "interview_id": null},
  "budget": {"max_iterations": 12, "max_tokens": 8000}
}
```

- `kind`: `chat|daily_brief|scan_triage|tailor|followup|interview|source_repair`.
- Returns `202 {run_id, status:"queued", stream_url}`.
- Validates the goal, model config, budget, and one-active-run lock.
- `agent_run_id` is created before the loop; a failure is traceable.

### `POST /api/agent/chat`

Same body as runs with `kind=chat`; returns an SSE stream directly (no polling). The first event is `run.started`; tool events and message deltas follow; the final event is `run.finished` or `approval.required`.

### `GET /api/agent/runs?kind=&status=&limit=&cursor=`

List runs: id, kind, goal (truncated), status, model, started/finished, tokens/cost, interrupt count, artifact count.

### `GET /api/agent/runs/{id}`

```json
{
  "run": {"id":"run_01","kind":"chat","status":"waiting","goal":"...","model":{"provider":"DeepSeek","name":"deepseek-chat"},"prompt_version":"1","tokens":{"input":1234,"output":567},"cost_usd":0.0012},
  "messages": [{"role":"assistant","content":"...","citations":[...]}],
  "tool_calls": [{"id":"tc_01","tool":"jobs.search","status":"ok","arguments":{...},"result":{...},"citations":[...],"started_at":"...","finished_at":"..."}],
  "interrupts": [{"id":"int_01","kind":"approval","tool":"documents.export","payload":{...},"status":"open"}],
  "artifacts": [{"kind":"document","entity_id":"doc_01"}],
  "final": null
}
```

- Tool arguments/results are bounded/redacted.
- `final` is the run's final user-visible answer/summary.
- `messages` excludes private chain-of-thought.

### `GET /api/agent/runs/{id}/stream`

SSE replay from the beginning (or `Last-Event-ID`). Public event types in `06-agent-runtime.md` §8.

### `POST /api/agent/runs/{id}/cancel`

Cancels a queued/running/waiting run. If a tool is mid-execution, it finishes safely or aborts; no outbound action after cancel. Returns the run.

### `POST /api/agent/runs/{id}/resume`

For an open interrupt:

```json
{
  "interrupt_id": "int_01",
  "response": {"approved": true, "feedback": "Approved for export", "auto_confirm": false}
}
```

or for a question:

```json
{"interrupt_id": "int_02", "response": {"answers": {"Which city?": "Tel Aviv"}}}
```

- Validates the open interrupt/run/session.
- Builds `InteractiveInput` and resumes `Runner.run_agent`.
- Returns 202 + stream URL, or the final run if synchronous.
- A second resolve is 409.

### `GET /api/agent/runs/{id}/approval`

Shortcut returning the pending approval summary for the run's open interrupt (if any).

## 3. Tool introspection

### `GET /api/agent/tools`

Returns name, description, input schema, permission class, idempotent, version. No secrets. Useful for debugging and docs.

### `GET /api/agent/tools/{name}/calls?limit=`

Recent calls for a tool (admin/debug). Bounded/redacted.

## 4. Interrupts and approvals

Existing approval endpoints remain:

- `GET /api/approvals`
- `GET /api/approvals/{id}`
- `POST /api/approvals/{id}/decide`
- `POST /api/approvals/{id}/execute`
- `POST /api/approvals/{id}/cancel`

Agent run link:

```json
{"approval": {"id":"apr_01","kind":"export_document","status":"pending","agent_run_id":"run_01","tool_call_id":"tc_09"}}
```

The UI approval card resolves via `POST /api/agent/runs/{run_id}/resume` (for the interrupted tool) or the standard approval decide/execute path for background requests. Both enforce the same persisted approval and human actor.

## 5. Resources

The resource API from v1 remains, now with optional `agent_run_id`:

- Today, profile, facts, jobs, matching, documents, applications, follow-ups, interviews, sources, settings, ops, export/backup/delete.
- `POST /api/jobs/{id}/tailor` becomes a shortcut that calls `documents.compose` + `documents.validate` and returns the draft; the agent path is preferred for a full run.
- `POST /api/sources/{id}/scan` is a tool-backed shortcut; the agent path can diagnose/repair.
- `GET /api/today` returns the latest agent brief + run link.

## 6. SSE event contract

```text
event: run.started      data: {run_id, kind, model}
event: message.delta    data: {text}
event: message.final    data: {message_id, content, citations}
event: tool.started     data: {tool_call_id, tool, arguments}
event: tool.finished    data: {tool_call_id, tool, status, summary, citations}
event: approval.required data: {interrupt_id, approval_id?, tool, preview_md, payload_hash, risks}
event: question.required data: {interrupt_id, questions}
event: run.waiting      data: {interrupt_id, run_id}
event: run.finished     data: {run_id, status, tokens, cost, artifacts}
event: run.failed       data: {run_id, code, message}
```

- Event IDs are monotonic; replay from `Last-Event-ID`.
- Heartbeat every 15s.
- The stream never includes secrets or full CV text; document content is fetched via the document endpoint after approval.

## 7. Error codes (agent-specific)

| Code | HTTP | Meaning |
|---|---|---|
| `agent_offline` | 503 | Model/runtime unavailable |
| `agent_budget` | 409 | Budget exceeded |
| `agent_lock` | 409 | Another run active for this session/goal |
| `mission_invalid` | 409 | Illegal mission/step transition |
| `mission_step_waiting` | 409 | Step requires approval/human action |
| `agent_interrupt_not_found` | 404 | No open interrupt |
| `agent_interrupt_stale` | 409 | Interrupt already resolved/expired |
| `agent_tool_denied` | 403 | Tool permission/approval denied |
| `agent_tool_schema` | 422 | Tool args invalid |
| `agent_run_cancelled` | 409 | Run cancelled |
| `model_auth` | 502 | Model credential rejected |
| `model_timeout` | 504 | Model timed out |
| `openjiuwen_unavailable` | 503 | Runtime import/version mismatch |

## 8. Auth and privacy

- Agent endpoints use the same auth/CSRF/Host checks.
- Run creation is rate-limited per client.
- SSE requires auth; no token in URL.
- The trace is local and exportable; `data.export` includes runs/messages/tool calls (redacted option).
- `data.delete` removes runs/messages/tool calls; approvals/audit retained only if the user chooses (default delete all).

## 9. CLI mapping

| CLI | API/tool |
|---|---|
| `scout ask "..."` | `POST /api/agent/chat` or local runtime stream |
| `scout agent run daily-brief` | `POST /api/agent/runs` |
| `scout agent runs` | `GET /api/agent/runs` |
| `scout agent show <id>` | `GET /api/agent/runs/{id}` |
| `scout scan` | tool `sources.scan` (direct tool path) |
| `scout tailor` | tool `documents.compose` + validate; returns approval request |
| `scout status` | today/health/tools |
| `scout export` | ops export |
