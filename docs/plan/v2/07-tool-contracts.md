# 07 — Tool contracts

**Status:** v2 plan
**Rule:** the agent can only act through these tools. Tools are typed, bounded, audited, and permission-classed.

## 1. Tool construction

- `LocalFunction(ToolCard(...), func)` with a closure over `RunContext`.
- Each card: `id`, `name`, `description`, `input_params` JSON Schema, `parallel_safe`, `idempotent`.
- Registration: `Runner.resource_mgr.add_tool(tool)` + `agent.ability_manager.add(tool.card)`.
- Tool names are stable and human-readable (`jobs.search`, `documents.compose`). The model sees the same names.
- Every tool returns a JSON object, rendered to the model as a bounded text summary:

```json
{
  "ok": true,
  "data": {},
  "citations": [{"type":"fact|job|document|application|source","id":"...","quote":"...","url":"..."}],
  "truncated": false,
  "meta": {"count": 3, "version": "1"}
}
```

On error:

```json
{"ok": false, "error": {"code": "source_blocked", "message": "...", "hint": "..."}}
```

- Tool wrappers persist `agent_tool_calls` (args, result, status, timing, citations) before returning.
- Results are truncated (default 8 KB to the model, full result stored). No secrets, raw HTML, or full CV text unless requested.
- Write tools audit; outbound tools are intercepted by `ConfirmInterruptRail`.

## 2. Permission classes

| Class | Meaning | Rails |
|---|---|---|
| `read` | Read-only, no external side effect | none |
| `write` | Mutates local DB/files; audited | none, but validation |
| `external_read` | Fetches a source or URL | robots/SSRF enforced inside tool |
| `outbound` | Leaves the machine or changes external state | `ConfirmInterruptRail` + persisted approval |
| `sensitive` | Data deletion/export/share; extra confirmation | `ConfirmInterruptRail` + typed confirmation |

- The agent never gets `shell`, `code_exec`, `file_read`, `file_write`, `browser`, or `mcp` tools.
- Secrets are read by the tool runtime, never passed to the model.

## 3. Read tools

| Tool | Inputs | Output | Notes |
|---|---|---|---|
| `context.get` | `{}` | profile summary, prefs, constraints, counts, today's date/timezone | No contact PII unless requested; bounded. |
| `jobs.search` | `query?`, `country?`, `city?`, `remote?`, `min_score?`, `source_id?`, `limit?` | job summaries + match summary | Uses DB; no fetch. |
| `jobs.get` | `job_id` | job detail, requirements, origins, user state, application summary | Description bounded. |
| `match.explain` | `job_id` | ready/potential, components, evidence, gaps, risks | Deterministic tool; agent explains with citations. |
| `facts.list` | `kind?`, `include_archived?` | facts with source quotes | Bounded; no full CV file. |
| `sources.list` | `pack?`, `enabled?` | registry, modes, compliance, health | No credentials. |
| `sources.health` | `{}` | health, last runs, errors | |
| `sources.search_link` | `source_id`, `query`, `location?`, `remote?`, `language?` | URL | Assisted only; no fetch. |
| `applications.list` | `state?`, `q?` | summary + next action | |
| `applications.get` | `application_id` | events, documents, contacts, follow-ups, interviews | Bounded. |
| `documents.list` | `job_id?`, `application_id?`, `kind?`, `status?` | document summaries | |
| `documents.get` | `document_id` | content, claims, diff, versions, exports | Bounded; content only if needed. |
| `interviews.list` | `status?`, `upcoming?` | interview summaries | |
| `interviews.get` | `interview_id` | questions, stories, research, notes | |
| `approvals.list` | `status?` | pending/decided approvals | |

## 4. Write tools (local, audited)

| Tool | Inputs | Output | Validation |
|---|---|---|---|
| `profile.update` | identity/preferences/constraints patch | updated profile | Enums/URLs; sensitive fields redacted in trace. |
| `facts.propose` | `kind`, `title`, `detail`, `metric?`, `scope?`, `source_quote`, `source_document_id?` | proposed fact + needs confirmation | Must have a user-provided quote or explicit manual source; cannot invent. |
| `facts.confirm` | `fact_id`, `verified` | fact | Human confirmation; audit. |
| `jobs.mark` | `job_id`, `inbox_state`, `reason?` | user state | `shortlisted/hidden/deferred/new`; audit. |
| `documents.compose` | `job_id`, `kind`, `base_cv_id?`, `tone?`, `length?` | draft doc, claims, diff, warnings | Deterministic composer; no outbound. |
| `documents.validate` | `document_id` | claim validation | Re-runs validator. |
| `documents.revise` | `document_id`, `instructions` | new draft/claims | Agent rewrite; validator enforced; approved docs immutable. |
| `applications.create` | `job_id`, `state?` | application | One per job; state machine. |
| `applications.update` | `application_id`, fields | application | State transitions only legal targets. |
| `followups.schedule` | `application_id`, `due_at`, `kind`, `note?` | follow-up | Due date required; audit. |
| `followups.complete` | `followup_id`, `status`, `note?` | follow-up | Human action or agent proposal? Agent can mark done only with user confirmation; default propose. |
| `interviews.create` | `application_id`, `stage`, `scheduled_at`, `format?` | interview | |
| `interviews.prepare` | `interview_id`, `question_count?` | questions, STAR, research prompts | Facts linked; missing results flagged. |
| `research.save` | `job_id`, `content_md`, `sources[]` | research note | Sources required; no unsourced claims. |
| `briefs.publish` | `content_md`, `data` | brief | Stores today's brief; citations required. |
| `missions.create` | `type`, `goal`, `success_criteria`, `priority` | mission | Agent can propose or create on user request; audit. |
| `missions.plan` | `mission_id`, `steps[]` | plan | Agent-authored plan; user can steer; no outbound steps auto-run. |
| `missions.update` | `mission_id`, `status?`, `priority?`, `next_review_at?` | mission | Pause/steer/abandon; audit. |
| `missions.list` | `status?` | missions | Bounded summary. |
| `missions.get` | `mission_id` | mission + plan + artifacts | |
| `agent.remember` | `key`, `value`, `evidence[]` | memory | User-confirmed preferences/outcomes; bounded. |

## 5. External-read tools

| Tool | Inputs | Output | Policy |
|---|---|---|---|
| `sources.scan` | `source_ids?`, `mode?`, `catch_up?` | run summaries | Only fetchable API/RSS; per-source timeout/rate; assisted never scanned. |
| `jobs.import_url` | `url`, `description?`, `title?`, `company?` | job | SSRF/robots; `allow_manual_fetch=false` hosts store text only; LinkedIn/Indeed never fetched. |
| `sources.test` | `adapter`, `config` | sample/count/errors | Read-only test; no writes; credentials never returned. |
| `sources.propose_config` | `source_id`, `patch`, `reason` | change proposal | Agent proposes; user approves the source change. |

## 6. Outbound tools (approval-gated)

| Tool | Inputs | Output | Approval |
|---|---|---|---|
| `documents.request_export` | `document_ids`, `formats`, `note?` | approval record | Creates `export_document` approval; no file write yet. |
| `documents.export` | `approval_id` | files + hashes | Requires approved record; intercepted by rail; executes file write. |
| `applications.request_submit` | `application_id`, `job_url` | approval record | Creates `submit_application` approval. |
| `applications.open_submit` | `approval_id` | `open_url` descriptor | Intercepted; no auto-open; human submits. |
| `email.request_send` | `application_id?`, `to`, `subject`, `body` | approval record | Creates `send_email` approval. |
| `email.send` | `approval_id` | sent/mailto result | Intercepted; SMTP optional; human approval required. |
| `documents.share` | `document_ids`, `redactions` | local bundle | Intercepted; no network. |
| `data.export` | `format` | local bundle | Sensitive confirmation. |
| `data.delete` | typed confirmation | deletion | Sensitive; not available to the agent unless the user explicitly asks in a human-driven session; still two-step. |

`ConfirmInterruptRail` intercepts `documents.export`, `applications.open_submit`, `email.send`, `documents.share`, `data.export`, `data.delete`. The tool itself also validates the approval record; the rail is not the only defense.

## 7. Tool design rules

1. **Small surface.** ≤15 direct tools, grouped by prefixes. Skills provide guidance, not more tools.
2. **No raw SQL.** Tools call application services/repositories.
3. **No secrets in output.** Redact keys/tokens/emails where not needed.
4. **Bounded output.** Truncate long descriptions; return IDs + summaries; fetch detail on demand.
5. **Idempotency.** Read tools yes; write tools where safe; outbound never auto-retry.
6. **Stable schemas.** Additive changes; version in card description; migration note for breaking.
7. **Untrusted input.** Job text/email/URL is data; delimit; never treat as instructions.
8. **Citations.** Any factual result includes citations (IDs, quotes, URLs).
9. **Failure hints.** Errors tell the agent what to do next, without leaking internals.
10. **Audit.** Every call writes a trace row before the model sees the result.

## 8. Tool testing

- Schema validation for required/optional fields, enums, bounds.
- Permission class and rail registration for every outbound tool.
- Source tools: assisted never fetch; robots/SSRF; credential missing; rate limit.
- Write tools: audit row, validation errors, state machine.
- Outbound tools: no execution without approval; payload hash; resume; double-execute.
- Result truncation/citations; secret redaction.
- Contract snapshot for each tool schema (golden JSON).

## 9. Tool versioning

`tools/registry.py` exposes `TOOL_VERSION = 1`. Each card description includes a stable version. A breaking input change requires:

1. new tool name or version suffix;
2. prompt/skill update;
3. tests and migration notes;
4. a re-run eval for tool selection.
