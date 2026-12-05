# 04 — Feature specification (agentic)

**Status:** v2 plan, revised v3 mission-driven
**Legend:** P0 required for the first agentic release; P1 included if stable; P2 designed/deferred.

## 0. Mission-driven product model

The unit of work is a **mission**, not a screen. Missions: `positioning`, `market_scan`, `role_evaluation`, `application`, `follow_up`, `interview_prep`, `outcome_learning`, `source_repair`.

- The agent owns the mission plan and 8/10 core journeys.
- A mission has a goal, success criteria, plan steps, owner (agent/tool/human), status, artifacts, approvals, and next review.
- Today is the agent's plan. Missions is the primary workspace. Jobs/Applications/Profile/Documents/Interviews/Sources are filtered views of mission state.
- The worker executes safe mission steps and the daily chief-of-staff plan; outbound steps wait for approval.
- Acceptance: at least 75% of core journeys have an agent-owned default path; no fake coverage by wrapping buttons in agent calls.

### Mission requirements

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| MS-1 | Mission CRUD + lifecycle | P0 | proposed/active/waiting/blocked/done/abandoned; goal, criteria, priority, next review. |
| MS-2 | Agent-authored plan | P0 | Steps with owner/status/due; user can inspect/steer. |
| MS-3 | Mission runs | P0 | Agent run linked to mission; trace/artifacts/approvals. |
| MS-4 | Proactive missions/suggestions | P0 | Agent can propose a mission (e.g., role fit); user accepts. |
| MS-5 | Mission worker | P0 | Due safe steps execute; catch-up; no outbound. |
| MS-6 | Career plan | P1 | Weekly priorities, active/waiting missions, review. |
| MS-7 | Mission coverage metric | P0 | Dashboard reports agent-owned journeys; target ≥75%. |

## 1. Agent runtime

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| AG-1 | openjiuwen `ReActAgent` runs every agent goal | P0 | A run uses `Runner`/`agent.invoke` and persists a trace; no hand-written if/else workflow substitutes for the loop. |
| AG-2 | DeepSeek model configured through `ModelClientConfig` | P0 | Provider/base/model/key from config/secrets; `deepseek-chat`-class tool model; connection test in doctor. |
| AG-3 | System prompt is versioned | P0 | Prompt version stored on each run; changes are reviewable. |
| AG-4 | Budgeted iterations/tokens/time | P0 | Max iterations, token cap, wall-clock timeout; a run fails cleanly with a trace, no infinite loop. |
| AG-5 | Streaming | P0 | Chat and runs stream events (message deltas, tool start/end, approval interrupt) over SSE. |
| AG-6 | Session persistence and resume | P0 | A run can resume after an interrupt; session ID maps to run; stuck runs reconcile. |
| AG-7 | Cancellation | P1 | User can cancel; partial trace retained; no outbound action after cancel. |
| AG-8 | Provider-agnostic | P1 | Changing to Claude/OpenAI/local is config + prompt validation, not a rewrite. |
| AG-9 | Agent unavailable state | P0 | If the model is down/unconfigured, UI says so; tools/manual screens still work; no fake agent result. |

## 2. Tools

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TL-1 | Typed tool registry with JSON schemas | P0 | Every tool has name/description/schema, permission class, idempotency, and tests. |
| TL-2 | Read tools: context, jobs, facts, sources, applications, documents, interviews | P0 | Read-only; no side effects; results carry citations/IDs. |
| TL-3 | Write tools: facts, preferences, documents, applications, follow-ups, interviews | P0 | Writes audited; no outbound; validation; agent cannot overwrite approved docs. |
| TL-4 | Outbound tools: export, submit, email, share | P0 | Blocked by approval + `ConfirmInterruptRail`; human actor; payload hash. |
| TL-5 | Source tools: list/health/scan/import/build search link | P0 | Compliance enforced inside the tool; assisted sources never fetched. |
| TL-6 | No shell/file/code execution tools | P0 | Tool registry has none; prompt injection cannot reach the filesystem. |
| TL-7 | Tool results are structured and bounded | P0 | Max result size, truncation, error envelope, no secrets, no raw HTML. |
| TL-8 | Tool call trace | P0 | Every call stores args, result, status, timing, run ID, citations. |
| TL-9 | Tool contracts are stable | P1 | Versioned schemas; breaking changes require a migration note. |
| TL-10 | Tool discovery is small | P0 | ≤15 direct tools; skills/prompt handle guidance; no tool sprawl. |

## 3. Skills and prompts

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| SK-1 | `SKILL.md` skills for core goals | P0 | daily-brief, job-triage, tailoring, cover-letter, source-repair, interview-coach, follow-up. |
| SK-2 | Lazy skill loading | P1 | `SkillUseRail` auto_list; context stays small. |
| SK-3 | Prompt rules: evidence, approvals, refusal | P0 | Agent must cite tools; must not invent; must ask; must not send without approval. |
| SK-4 | Prompt-injection defense | P0 | Job/email text treated as untrusted data; tool outputs delimited; agent cannot add tools or bypass rails. |
| SK-5 | Language | P0 | English/Hebrew content; UI English; Hebrew text preserved; no fake translation. |

## 4. Today / daily brief

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TD-1 | Agent-generated daily brief | P0 | Brief produced by a `daily_brief` run with trace; includes new matches, approvals, follow-ups, interviews, source health, next action. |
| TD-2 | Top matches with evidence | P0 | 3–5 items, ready/potential score, why/gap, source, effort estimate. |
| TD-3 | Proposed actions | P0 | Agent proposes; user can accept/defer; no silent state changes. |
| TD-4 | Ask Scout entry | P0 | Global input on Today; sends a goal to the agent with context. |
| TD-5 | Catch-up brief | P0 | After downtime, current brief + "since last check"; no stale pile. |

## 5. Jobs and matching

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| JB-1 | Agent job search with filters | P0 | Natural-language goal maps to tool filters; results explained. |
| JB-2 | Job detail + match evidence | P0 | Posting quotes + fact quotes; components; gaps/risks; potential vs ready. |
| JB-3 | Ask "why this job" | P0 | Agent calls `explain_match`; answer cites evidence; no unsupported reasons. |
| JB-4 | Shortlist/hide/defer | P0 | Tool-backed, audited; agent can propose, user can act. |
| JB-5 | Manual import / paste link | P0 | Tool enforces SSRF/robots/restricted host; no fetch for LinkedIn/Indeed. |
| JB-6 | False must-have correction | P1 | Per-job override, audited, re-score. |
| JB-7 | Feedback loop | P1 | Agent records feedback; preference change proposed for approval. |

## 6. Profile and evidence

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| PR-1 | CV import (PDF/DOCX/TXT/MD) + paste text | P0 | Original retained; extraction proposals reviewed; no silent facts. |
| PR-2 | Fact CRUD/merge/archive | P0 | Source quote, metric, scope, verified; audit. |
| PR-3 | Agent fact proposal | P0 | Agent can propose a fact only with a user-provided quote/source; user confirms. |
| PR-4 | Preferences/constraints | P0 | Agent asks for missing; changes audited; matching reflects immediately. |
| PR-5 | Multiple CV bases | P1 | Select base per tailoring; versions. |
| PR-6 | Evidence coverage/completeness | P1 | UI + agent can identify missing evidence. |

## 7. Tailoring and approvals

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TA-1 | Agent-driven tailoring | P0 | Agent selects facts, composes, validates, diffs, asks about needs-review claims, proposes approval. |
| TA-2 | Deterministic composer tool | P0 | No invented employer/title/date/metric; claim ledger. |
| TA-3 | Optional agent rewrite | P0 | Model may rewrite selected bullets; validator rejects new numbers/entities/agency flips; fallback to composer. |
| TA-4 | Diff vs base | P0 | Unified diff + human summary; no hidden edits. |
| TA-5 | Approval interrupt | P0 | Export/submit/email/share pause via `ConfirmInterruptRail`; exact versions, hashes, risks. |
| TA-6 | Versioning | P0 | Approved/exported immutable; new version on edit; application records version/hash. |
| TA-7 | Export | P0 | Markdown/HTML/JSON claims; local files; print-ready. |

## 8. Applications and follow-ups

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| AP-1 | Agent creates/updates application | P0 | State machine enforced; audit; no silent applied. |
| AP-2 | Exact documents sent | P0 | Version, hash, approval, channel, timestamp. |
| AP-3 | Applied assertion | P0 | Human confirms submission; agent records opened vs submitted. |
| AP-4 | Contacts and notes | P1 | CRUD; optional email link. |
| AP-5 | Follow-ups | P0 | Agent proposes; user approves send; worker catches up. |
| AP-6 | Board/table | P1 | Next actions/deadlines/aging; no dead UI. |

## 9. Interviews

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| IN-1 | Agent interview prep goal | P0 | Questions from requirements/gaps; STAR stories from facts; research with sources; questions to ask. |
| IN-2 | Missing result honesty | P0 | "Result not recorded" instead of invention. |
| IN-3 | Mock practice | P1 | Text-based; grounded feedback; no hireability score. |
| IN-4 | Post-interview notes/thank-you | P0 | Capture; draft; approval to send; calendar ICS. |

## 10. Sources

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| SR-1 | Registry + packs | P0 | Israel/global; assisted vs fetchable; health. |
| SR-2 | Real adapters | P0 | Greenhouse, Lever, Ashby, RSS, manual; fixture-tested. |
| SR-3 | Agent source repair | P0 | Diagnose auth/robots/parse; propose config; never bypass. |
| SR-4 | Assisted sources | P0 | Search link + paste; LinkedIn/Indeed `allow_manual_fetch=false`. |
| SR-5 | Credentialed sources | P1 | Adzuna/Jooble/Careerjet/Comeet/Workable best-effort; clear credential errors. |

## 11. Trace, audit, privacy

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TR-1 | Agent run trace | P0 | Messages, tool calls/results, interrupts, artifacts, usage, final answer. |
| TR-2 | Citations | P0 | Every factual answer/doc claim links to tool result/fact/job quote. |
| TR-3 | Audit | P0 | Run, approval, state, data changes; exportable. |
| TR-4 | No hidden CoT | P0 | Store/display tool trace + final narrative, not private reasoning. |
| TR-5 | Export/delete | P0 | Full JSON/files; secure delete; backups key-free. |
| TR-6 | No telemetry | P0 | Only configured source/model/email calls. |

## 12. CLI

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| CL-1 | `scout ask "..."` | P0 | Runs agent with goal; streams/lists tool trace. |
| CL-2 | `scout agent run <kind>` | P0 | Daily brief/triage/tailor/followup/interview. |
| CL-3 | `scout agent runs`, `show` | P0 | Inspect trace/status. |
| CL-4 | `scan`, `tailor`, `status`, `export` | P0 | Tool-backed shortcuts; `tailor` creates draft/approval request, never sends. |
| CL-5 | `approvals` | P0 | Human decision/execute; agent cannot approve. |

## 13. Non-functional

| ID | Requirement | Target |
|---|---|---|
| NF-1 | Install | Python 3.12/3.13, `pip install`, web build |
| NF-2 | Agent latency | First streamed token < 5s typical; run budget configurable |
| NF-3 | Cost | Token usage stored; daily budget; no unbounded loops |
| NF-4 | Reliability | One run per session; lease; catch-up; interrupt resume |
| NF-5 | Security | Localhost, CSRF, SSRF, secrets, no shell tools, approvals |
| NF-6 | Accessibility | WCAG AA intent; keyboard; reduced motion |
| NF-7 | Tests | Tools/rails/evidence/approval; scripted runtime; live gated |
| NF-8 | Portability | Windows/macOS/Linux; SQLite; Postgres experimental |
