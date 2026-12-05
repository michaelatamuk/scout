# 16 — Roadmap, risks, open questions (agentic)

**Status:** v2 plan

## 1. Milestones

### M0 — Runtime spike (first)

- Python 3.13 venv; install `openjiuwen==0.1.21`.
- Build a bare `ReActAgent` with DeepSeek `deepseek-chat`, one toy tool, `Runner.run_agent`.
- Verify tool calling, streaming, interrupt/resume with `ConfirmInterruptRail`, `AskUserRail`.
- Verify `SkillUseRail`.
- **Exit:** a scripted + live smoke run works; Python/version constraints documented.

### M1 — Tool layer

- `RunContext`, tool registry, `LocalFunction` factory, trace writer.
- Read tools: context/jobs/facts/sources/applications/documents/interviews.
- Write tools: facts.propose/confirm, jobs.mark, documents.compose/validate, applications, followups, interviews, briefs.
- Outbound tools with persisted approvals + rails.
- Tool contract tests.

### M2 — Agent runtime + trace

- `OpenJiuwenRuntime`, prompts/system, goal templates, skills.
- `agent_runs/messages/tool_calls/interrupts/artifacts` persistence.
- SSE mapping; interrupt/resume; budget/cancel.
- Scripted runtime for tests.
- CLI `ask`/`agent`; API runs/stream/resolve.
- **Exit:** daily brief/chat run end-to-end with trace and HITL.

### M3 — Product loop

- Today brief + Agent console + trace UI.
- Jobs + Ask why + evidence.
- Tailoring + approval + application link.
- Applications/follow-ups.
- Interview prep.
- Sources/source repair.
- **Exit:** full demo loop with DeepSeek + scripted fallback.

### M4 — Worker + resilience

- Scheduled goals, lease, catch-up, restart reconciliation.
- Budgets/cost, model failure UX, trace retention.
- Backups/export/delete.
- **Exit:** 72h downtime catch-up; no duplicate outbound.

### M5 — Release

- Security/legal review, docs, CI, wheel, public repo.
- Live DeepSeek eval; update prompt/model as needed.
- **Exit:** definition of done.

## 2. Definition of done

- openjiuwen `ReActAgent` runs daily brief, chat, tailoring, follow-up, interview prep.
- DeepSeek model configured; tool calling reliable enough; provider swap documented.
- Typed tools with trace/citations; no shell/file/browser tools.
- `ConfirmInterruptRail` + persisted approvals; no outbound without human.
- Evidence/claim validator; no ungrounded approved document.
- Agent console/trace, Today, Jobs, Tailoring, Applications, Interviews, Sources, Settings.
- Worker catch-up; SQLite; local-first; export/delete.
- Tests: tools, HITL, trace, prompt injection, scripted runtime, API/CLI/worker, E2E.
- README install/run/model/privacy/sources.
- Public GitHub repo.

## 3. Risks

| # | Risk | L | I | Mitigation | Trigger |
|---|---|---|---|---|---|
| R1 | DeepSeek tool-calling unreliable | M | H | Tool schemas, few tools, eval, max iterations, prompt; try another DeepSeek model/provider | If eval <80% tool correctness, change model/prompt before UI polish |
| R2 | openjiuwen beta/API drift | M | H | Pin 0.1.21, wrap runtime, scripted tests, doctor | If upgrade breaks, stay pinned; adapter isolates |
| R3 | Python 3.14 environment | H | M | 3.13 venv, doctor, CI matrix | If install fails, use 3.12 |
| R4 | Prompt injection from job text | H | M | No shell/file tools, delimit data, tool schemas, rails | If injection reaches outbound, block release |
| R5 | HITL fatigue / blind approvals | M | H | Clear cards, exact versions, one action, reject feedback | If users skim, add diff-first UI, not auto-approve |
| R6 | Cost/latency | M | H | Budgets, streaming, truncation, daily caps, cheaper model | If daily brief > budget, narrow scope/cache |
| R7 | Agent hallucination despite tools | M | H | Citations, validator, "not found", trace | If unsupported claims appear, tighten prompt/validator |
| R8 | Nondeterminism/regression | H | M | Scripted eval, golden traces, prompt version, live eval | If regressions, pin prompt/model |
| R9 | DeepSeek privacy/jurisdiction | M | H | Disclosure, local model option, minimal data, no secrets | If user objects, switch to local/other provider |
| R10 | Dependency footprint | H | M | Pin, audit, slim extras, Docker docs | If build too heavy, isolate runtime extra |
| R11 | Tool sprawl | M | M | ≤15 tools, skills for guidance, review | If >15, merge/read tools |
| R12 | Worker duplicate outbound | L | H | Lease, persisted approvals, idempotency, no auto-retry | If duplicate, stop release |
| R13 | Trace PII leakage | M | H | Redaction, retention, export redact, logs | If leak, purge/rotate |
| R14 | UI complexity | M | M | Agent console + Today + trace; manual equivalents | If confusing, simplify trace default |
| R15 | Scope/time | H | H | Runtime spike first; vertical slice; P2 defer | If behind, cut P2, not approvals/tests |
| R16 | Model provider lock-in | L | M | `ModelClientConfig`, config, docs | If locked, adapter refactor |

## 4. Open questions

1. **DeepSeek model:** `deepseek-chat` vs a newer tool-capable model. Decide after the M0 spike; record tool-correctness scores.
2. **Hosted vs local model:** default DeepSeek API; local OpenAI-compatible as documented alternative. Do we ship a local-model profile in v1?
3. **Single agent vs AgentTeams:** single `ReActAgent` v1; specialists (Sourcer/Match/Writer/Coach) later.
4. **Ask Scout vs scheduled runs:** both; chat is first-class. Confirm UI priority.
5. **Approval granularity:** one approval per export/send; batch approvals later?
6. **Trace retention:** 90 days default; user-configurable.
7. **Hebrew UI:** English chrome, Hebrew content v1; full RTL later.
8. **Postgres:** experimental; SQLite supported.
9. **PDF:** browser print v1; direct PDF later.
10. **Name/package:** GitHub `scout`, distribution `scout-career`, CLI `scout`.

## 5. Kill switches

- If DeepSeek tool calling fails eval, switch model/provider before building more UI.
- If HITL cannot guarantee no side effect, do not ship outbound tools.
- If openjiuwen cannot run on the target Python, use a subprocess/HTTP runtime adapter or pin a compatible Python.
- If cost/latency is unacceptable, reduce scheduled goals and tool result sizes.
- If prompt injection reaches a write/outbound tool, stop and fix before release.

## 6. Post-v1

- AgentTeams specialists.
- Local model profile.
- Calendar/email integrations.
- Weekly review/outcome analytics.
- Target-company/VC portfolio source packs.
- Encrypted vault.
- Full RTL UI.
- Direct PDF.
- Shared redacted bundles for coaches.
