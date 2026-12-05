# Scout v2 — executive summary (agentic revision)

**Status:** revised plan for approval, 2026-12-05
**Supersedes:** the deterministic-orchestration plan in `docs/plan/` (retained for market research, source compliance, and tool-level detail).
**Runtime:** openjiuwen `0.1.21` `ReActAgent` + `Runner`
**Initial model:** DeepSeek (tool-calling chat model), provider-agnostic through `ModelClientConfig`
**Language/runtime:** Python 3.12/3.13 (openjiuwen requires `<3.14`)

## The correction

Scout is an **agentic career operator**, not a deterministic pipeline with an optional LLM.

The agent owns the loop: it decides what to investigate, calls tools, observes results, repairs failures, drafts, reflects, asks the user, and proposes actions. The deterministic layer is the agent's **toolbox and guardrail**: source adapters, evidence ledger, claim validator, approval state, application state, audit.

The product is still not the model call. It is the **agent + tools + evidence + approvals + durable state**. DeepSeek is the first model; the runtime is openjiuwen; the model can change without changing the product.

## What the user experiences

- **Today:** the agent's daily brief, with proposed actions, reasons, and citations.
- **Ask Scout:** a chat/run surface for goals like "find backend roles in Tel Aviv under 45 minutes, explain the top three, and tailor my CV for the best one."
- **Agent trace:** every run shows the tools it called, the results, approvals, artifacts, and citations — not a hidden chain of thought.
- **Approval interrupts:** when the agent wants to export, email, submit, share, or change something risky, the run pauses and asks a human. The UI shows the exact payload and version.
- **Jobs / Applications / Interviews:** agent-assisted workspaces built on the same tools; the agent can act, but the human can also drive.
- **Worker:** scheduled agent goals (morning brief, scan/triage, follow-up review, interview prep) with catch-up and persisted traces.

## Why openjiuwen, not Claude Agent SDK

- openjiuwen is a general agent runtime: `ReActAgent`, tools, skills, sessions, interrupts, streaming, tracing, teams, provider abstraction.
- Claude Agent SDK is a coding-agent harness built around Claude Code; excellent for repositories/files/shell, narrower for a career product.
- Scout needs domain tools, long-running state, human approval, evidence, and model choice. openjiuwen fits directly.
- DeepSeek is first-class in openjiuwen's model client; Claude is a provider swap later, not an architecture change.
- openjiuwen can even wrap Claude Code as a harness provider later without making it the product runtime.

## What ships in the first agentic version

- **Mission-driven product:** missions (positioning, market scan, role evaluation, application, follow-up, interview prep, outcome learning, source repair) are the unit of work. The agent owns the plan and most core journeys.
- openjiuwen `ReActAgent` with a versioned system prompt, DeepSeek model config, max-iteration/token budgets.
- Typed tools: context, missions, sources, jobs, matching, facts, documents, approvals, applications, follow-ups, interviews, briefs.
- Skills (`SKILL.md`) for daily brief, job triage, tailoring, cover letters, source repair, interview coaching, follow-up.
- `ConfirmInterruptRail` on outbound/risky tools; `AskUserRail` for missing information.
- Agent runs/messages/tool calls/interrupts/artifacts persisted; run IDs on approvals/documents/applications.
- SSE streaming for chat/runs, interrupt/resume, cancellation.
- Local web GUI with Today (Scout's plan), Missions, Agent console/trace, Jobs, Applications, Profile, Documents, Interviews, Sources, Settings.
- CLI: `scout ask`, `scout mission`, `scout agent run`, plus tool-backed `scan`, `tailor`, `status`, `export`.
- Worker scheduled mission steps and chief-of-staff runs with lease/catch-up.
- Tests: mission coverage, tool contracts, HITL interrupt/resume, trace/evidence, approval bypass, prompt injection, scripted runtime; live model tests gated.
- README, docs, CI, public GitHub repo.

## Non-goals

Not a SaaS, not a multi-tenant CRM, not a mass auto-applier, not a LinkedIn scraper, not a general agent framework, not a coding agent. No shell/file execution tools for the career agent. No outbound action without a human approval. No model-provider lock-in.

## Definition of done

A new user can import a CV, ask Scout for roles, watch the agent scan/search/explain, tailor a document, approve an export, create and track an application, prepare for an interview, run the worker after downtime, inspect every tool call and citation, and export/delete all data. The agent must refuse to invent facts or send anything without approval, and the UI must make both visible.

## Key risks

Model/tool-calling reliability with DeepSeek; prompt injection from job text; HITL UX; latency/cost; openjiuwen Python/version constraints; agent nondeterminism and eval difficulty; privacy of sending career data to a hosted model; tool sprawl. The plan addresses each with narrow tools, validators, rails, budgets, traces, and a scripted test runtime.

## Approval gate

The agentic direction is approved by the user ("go now" after choosing DeepSeek). The next gate is this revised plan. Implementation resumes only after explicit plan approval; the uncommitted deterministic foundation is retained only as prospective tool code.
