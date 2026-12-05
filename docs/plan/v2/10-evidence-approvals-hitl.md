# 10 — Evidence, approvals, and HITL

**Status:** v2 plan
**Core rule:** the agent can propose; a human approves; evidence survives.

## 1. The three chains in an agentic product

1. **Fact chain:** source document → extracted quote → fact → document claim.
2. **Job chain:** source → raw posting → normalized job → requirement quote → match evidence.
3. **Action chain:** user goal → agent run → tool call → approval interrupt → human decision → execution → application event → file hash.

The agent's trace ties all three together. A user can open an assistant message, a document claim, or an application document and walk to the facts, quotes, approval, and tool call that produced it.

## 2. Evidence contract for the agent

- A factual claim in a final answer must cite a tool result, fact, job quote, or document. The prompt requires it; the UI validates that every `citations` entry resolves.
- A factual claim in a generated document must pass the claim validator. The validator is a tool (`documents.validate`) and an export gate.
- A match explanation must use the deterministic `match.explain` evidence; the agent can summarize but not add reasons.
- A company research note must list sources; the agent cannot invent funding, culture, or headcount.
- If the evidence is missing, the agent says so. It may propose adding a fact, but it cannot create one without a user-provided quote/source.
- A tool result is the source of truth over the model's memory. The prompt says this explicitly.
- Citations are structured:

```json
{"type":"fact","id":"fact_01","quote":"...","url":""}
{"type":"job","id":"job_01","quote":"5+ years Python","url":"https://..."}
{"type":"document","id":"doc_01","quote":"...","url":""}
```

## 3. Approval model

Unchanged invariants from v1, now linked to runs:

- Approval kinds: `export_document`, `submit_application`, `send_email`, `share_document`, plus `data_export`/`data_delete` as sensitive.
- Status: `pending`, `approved`, `rejected`, `executed`, `failed`, `expired`.
- Payload hash covers kind + payload; export payload includes per-document `content_sha256`/`diff_sha256`; documents freeze on request.
- Human actor derived server-side; agent/service actors refused.
- Execution idempotent; payload/content rechecked; no auto-retry of email.
- `agent_run_id` and `tool_call_id` recorded.

## 4. HITL with openjiuwen rails

### 4.1 ConfirmInterruptRail

Register on outbound tools:

```python
from openjiuwen.harness.rails import ConfirmInterruptRail
agent.register_rail(ConfirmInterruptRail(tool_names=[
    "documents.export",
    "applications.open_submit",
    "email.send",
    "documents.share",
    "data.export",
    "data.delete",
]))
```

Flow:

1. Agent calls `documents.export`.
2. Rail pauses before execution; result type `interrupt`.
3. Scout persists `agent_interrupts` + a pending `approvals` record with preview/hash/risks.
4. UI shows "Agent paused: export documents" with exact files/versions.
5. User approves/rejects; Scout builds `InteractiveInput` and resumes `Runner.run_agent`.
6. Tool executes only after approval; then the run continues and records the result.

Rejection: the tool does not execute; feedback returns to the agent as a tool message; the agent may revise and request again. The run never blocks forever: an expiry cancels the interrupt.

### 4.2 AskUserRail

Register always:

```python
from openjiuwen.harness.rails import AskUserRail
agent.register_rail(AskUserRail())
```

Use for missing salary floor, city, authorization, language level, notice period, or ambiguous goals. The UI shows questions/options; answers resume the run. Answers are persisted as messages and proposed profile changes (user confirms).

### 4.3 Double gate

The rail is not the only defense:

- The tool wrapper checks `approvals` status/hash before execution.
- The API decision endpoint also enforces human actor/expiry.
- The worker never decides or executes outbound actions.
- A background run can create a `pending` approval; it waits for a human. It cannot self-resume with `approved:true` from the model.

## 5. What the agent may do without approval

- Read tools, search, match, explain.
- Compose drafts, validate, diff.
- Create an application record in `discovered`/`shortlisted`/`tailoring` (internal state; audited).
- Create an application event, schedule a follow-up (not send).
- Create an interview prep, save research notes (with sources).
- Publish a daily brief (local artifact; no external side effect).
- Propose a fact/preference change (requires user confirmation).

## 6. What always requires approval

- Exporting documents to files (outbound local artifact; also creates application documents).
- Opening/submitting an application (human opens/submits; agent never auto-fills).
- Sending any email/message.
- Sharing a bundle.
- Exporting/deleting all data (sensitive; typed confirmation).
- Changing source credentials/config in a way that increases access (user confirmation).

## 7. Application traceability

An application detail shows:

- the agent run(s) that touched it;
- document versions + hashes + approvals;
- `opened` vs `submitted` events;
- contacts, follow-ups, interviews;
- "what the agent did not do" (e.g., "did not submit; did not claim visa sponsorship").

## 8. Claim validation in the loop

- `documents.compose` returns claims with `grounded|needs_review|rejected`.
- `documents.revise` (agent rewrite) re-runs validation; rejected claims are returned to the agent with a plain-language reason.
- The agent may revise up to 2 times; then it must ask the user or revert to the deterministic draft.
- Export approval is blocked if any claim is `rejected` or unconfirmed `needs_review`.
- The UI shows the exact failed span and the fact it tried to use.

## 9. Audit and trace

Every agent run writes:

- `agent_runs` (goal, model, prompt version, status, usage);
- `agent_messages` (visible messages only);
- `agent_tool_calls` (args/results bounded, timing, status, citations);
- `agent_interrupts` (payload/decision);
- `agent_artifacts` (brief/document/application/interview/export);
- `audit_log` entries for writes/approvals.

No private chain-of-thought. The "why" shown to the user is the tool trace + final explanation + citations, not hidden reasoning tokens.

## 10. Failure and abuse cases

| Case | Response |
|---|---|
| Model invents a metric | Validator rejects; document cannot be approved; trace records the failed claim. |
| Prompt injection in a job description | Treated as data; tools don't accept instructions; no shell/file tools; agent still must cite. |
| Model calls an outbound tool without approval | Rail interrupts; no side effect; persisted approval pending. |
| Model tries to approve its own action | No approval tool for the model; human actor required; 403. |
| Interrupt replay/double resume | Second resume 409; idempotent execution; one side effect. |
| Tool result includes malicious HTML | Text-only normalization; UI escapes; no script execution. |
| Agent loops | Max iterations/tool calls; budget stop; partial trace. |
| Worker crashes after approval | Lease/reconcile; no auto re-execution; user can retry idempotently. |
| Source blocked | Tool returns `source_blocked`; agent proposes assisted link; never bypasses. |

## 11. Acceptance tests

1. A run that exports documents pauses; no file exists before approval; after approval files exist and hashes match.
2. A rejected interrupt returns feedback and the agent can revise; no side effect.
3. An agent-created approval has `agent_run_id` and `tool_call_id`.
4. An agent cannot decide an approval; a human can.
5. A document with a fabricated metric cannot be approved; the trace shows why.
6. A prompt-injected job description cannot call a tool or create a fact.
7. A `waiting` run cannot execute tools until resumed.
8. A double resume produces one execution.
9. Every assistant factual answer has resolvable citations (or an explicit "not found").
10. `scout export` includes the agent trace, approvals, documents, facts, and application events.
