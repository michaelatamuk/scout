# 17 — Agentic boundary: where agency earns its keep

**Status:** v2 plan, added after the design question "is an agent runtime really needed?"
**Purpose:** prevent agent-for-everything. Use the runtime where it adds judgment and recovery; use deterministic code where exactness is cheaper and safer.

## 1. The test

A step belongs to the agent only if at least two are true:

1. The user's goal is open-ended and needs planning.
2. The next step depends on the result of a previous tool call.
3. The system must choose among multiple tools/workflows.
4. The task benefits from a durable run with interrupts, questions, or resume.
5. The output is a judgment/explanation, not a computed fact.

If a step is a fixed transformation, it is a tool, not an agent task.

## 2. Boundary table

| Step | Owner | Why |
|---|---|---|
| Scheduled source fetch/normalize/dedupe | Deterministic worker | Fixed transformation; cheap, reliable, no judgment. |
| Fit score/components/evidence | Deterministic tool | Must be reproducible and auditable; the agent explains, never invents. |
| Claim validation | Deterministic tool | Safety invariant; cannot be model discretion. |
| Document assembly | Deterministic composer | No fabrication by construction. |
| Approval state/application state/audit | Deterministic state machines | Correctness and traceability. |
| Source health check | Mostly deterministic | Fixed checks; agent interprets and proposes repairs. |
| Daily brief | Agent run | Chooses what to inspect, explains, proposes; multi-tool. |
| Find/triage roles from a goal | Agent run | Open-ended, filters/tool choice, explanation. |
| "Why this job?" | Agent run (grounded) | Explanation using `match.explain`; not a new score. |
| Tailoring revision loop | Agent run + tools | Compose → validate → revise → ask → approve. |
| Source repair | Agent run + tools | Diagnose, test, propose; tool enforces compliance. |
| Interview prep | Agent run + tools | Multi-source synthesis; facts + research. |
| Follow-up review | Agent run + tools | Decide who needs a nudge, draft, approve. |
| Chat | Agent run | Delegation interface. |
| Settings/data delete | Human UI | Sensitive, not delegated. |

## 3. Runtime usage pattern

```text
Deterministic worker:
  scan sources → normalize → dedupe → update health → enqueue agent goal?

Agent run (only when useful):
  context → search → explain → compose → validate → ask → propose approval
        ↑                                      ↓
        └────────── tool results ←─────────────┘

Deterministic tools:
  source adapters, scorer, composer, validator, approval/application state, audit
```

- The worker does **not** call the model per source. It scans deterministically, then optionally triggers one `scan_triage`/`daily_brief` run.
- The API can expose manual tool-backed shortcuts (`scan`, `tailor`, `status`) without a model.
- The agent is the default for open-ended goals and the daily brief; buttons remain for exact actions.
- The agent cannot override a deterministic tool's result; it can ask the user, revise inputs, or propose a change.

## 4. Cost/latency budget

- Scheduled model runs: daily brief (1), optional triage (1–2), follow-up review (1), interview prep (on demand).
- Chat: on demand, budgeted.
- No model call for every job, every source, every page load.
- Tool results are truncated; details fetched only when needed.
- If a daily brief costs more than the configured budget, reduce scope or cache.

## 5. When to reduce agency

- Tool selection accuracy below the eval threshold.
- Agent adds no measurable value over a manual/workflow path.
- Cost or latency makes the daily loop unpleasant.
- HITL friction causes blind approvals.
- Prompt injection reaches a write/outbound tool.

In those cases, reduce the agent to the goals where it demonstrably helps; do not defend the architecture.

## 6. What this means for the build

- Build the deterministic tool layer first; it is useful with or without the agent.
- Build the openjiuwen runtime behind `AgentRuntime`; the UI/API do not depend on its internals.
- Ship the scripted runtime for tests and demo; the product must be explorable without a live model.
- Measure: tool correctness, evidence coverage, time-to-approved, cost per useful action, HITL comprehension.
