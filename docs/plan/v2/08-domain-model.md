# 08 — Domain model and schema (agentic)

**Status:** v2 plan
**Base schema:** `../06-domain-model.md` remains the resource model (profile, facts, jobs, matches, documents, approvals, applications, interviews, sources, audit). This file adds the agent runtime tables and run links.

## 1. New aggregates

```text
AgentRun ──< AgentMessage
         ├──< AgentToolCall ──> AgentInterrupt
         ├──< AgentArtifact
         └──< AgentMemory (optional scope)

AgentRun ──> Approval / GeneratedDocument / Application / DailyBrief
```

Every agent-created artifact carries `agent_run_id` for provenance. Every outbound approval carries the run and tool call that requested it.

## 2. Tables

```sql
CREATE TABLE missions (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,                 -- positioning|market_scan|role_evaluation|application|follow_up|interview_prep|outcome_learning|source_repair
  title TEXT NOT NULL,
  goal TEXT NOT NULL,
  success_criteria TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'proposed', -- proposed|active|waiting|blocked|done|abandoned
  priority INTEGER NOT NULL DEFAULT 3,
  constraints_json TEXT NOT NULL DEFAULT '{}',
  created_by TEXT NOT NULL DEFAULT 'user',
  next_review_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE mission_steps (
  id TEXT PRIMARY KEY,
  mission_id TEXT NOT NULL REFERENCES missions(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  title TEXT NOT NULL,
  owner TEXT NOT NULL DEFAULT 'agent', -- agent|tool|human
  status TEXT NOT NULL DEFAULT 'pending', -- pending|running|waiting|done|skipped|failed
  due_at TEXT,
  input_json TEXT NOT NULL DEFAULT '{}',
  output_json TEXT NOT NULL DEFAULT '{}',
  agent_run_id TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE mission_events (
  id TEXT PRIMARY KEY,
  mission_id TEXT NOT NULL REFERENCES missions(id) ON DELETE CASCADE,
  at TEXT NOT NULL,
  type TEXT NOT NULL,
  summary TEXT NOT NULL,
  data_json TEXT NOT NULL DEFAULT '{}',
  actor TEXT NOT NULL DEFAULT 'agent',
  agent_run_id TEXT NOT NULL DEFAULT ''
);

CREATE TABLE mission_artifacts (
  id TEXT PRIMARY KEY,
  mission_id TEXT NOT NULL REFERENCES missions(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE career_plan (
  id TEXT PRIMARY KEY,
  week_start TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  priorities_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(week_start)
);

CREATE TABLE agent_commitments (
  id TEXT PRIMARY KEY,
  mission_id TEXT REFERENCES missions(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE agent_suggestions (
  id TEXT PRIMARY KEY,
  mission_id TEXT REFERENCES missions(id) ON DELETE SET NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  rationale TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL
);

ALTER TABLE agent_runs ADD COLUMN mission_id TEXT NOT NULL DEFAULT '';
```

Indexes:

```sql
CREATE INDEX idx_missions_status ON missions(status, priority, updated_at DESC);
CREATE INDEX idx_mission_steps_mission ON mission_steps(mission_id, seq);
CREATE INDEX idx_mission_steps_due ON mission_steps(status, due_at);
CREATE INDEX idx_mission_events_mission ON mission_events(mission_id, at);
CREATE INDEX idx_agent_runs_mission ON agent_runs(mission_id, created_at DESC);
```

## 3. Tables

```sql
CREATE TABLE agent_runs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,                 -- daily_brief, scan_triage, tailor, followup, interview, chat, source_repair
  goal TEXT NOT NULL,
  status TEXT NOT NULL,               -- queued|running|waiting|succeeded|failed|cancelled|budget_exceeded
  trigger TEXT NOT NULL,              -- web|cli|worker
  session_id TEXT NOT NULL,           -- openjiuwen session/conversation id
  parent_run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL,
  model_provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  summary TEXT NOT NULL DEFAULT '',
  error TEXT NOT NULL DEFAULT '',
  token_input INTEGER NOT NULL DEFAULT 0,
  token_output INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE agent_messages (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  role TEXT NOT NULL,                 -- system|user|assistant|tool
  content TEXT NOT NULL DEFAULT '',
  tool_call_id TEXT NOT NULL DEFAULT '',
  citations_json TEXT NOT NULL DEFAULT '[]',
  visible INTEGER NOT NULL DEFAULT 1 CHECK(visible IN (0,1)),
  created_at TEXT NOT NULL
);

CREATE TABLE agent_tool_calls (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  tool_name TEXT NOT NULL,
  tool_call_id TEXT NOT NULL DEFAULT '',
  arguments_json TEXT NOT NULL DEFAULT '{}',
  result_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL,               -- running|ok|error|interrupted|denied
  approval_id TEXT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  error TEXT NOT NULL DEFAULT '',
  citations_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE agent_interrupts (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  tool_call_id TEXT NOT NULL,
  kind TEXT NOT NULL,                 -- approval|question
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',-- open|resolved|expired|cancelled
  created_at TEXT NOT NULL,
  resolved_at TEXT,
  response_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE agent_artifacts (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,                 -- brief|document|application_event|interview|export|research
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  path TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE agent_memory (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL,                -- profile|matching|source|outcome
  key TEXT NOT NULL,
  value_json TEXT NOT NULL,
  evidence_json TEXT NOT NULL DEFAULT '[]',
  user_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(user_confirmed IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(scope, key)
);
```

Additions to existing tables:

```sql
ALTER TABLE approvals ADD COLUMN agent_run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL;
ALTER TABLE approvals ADD COLUMN tool_call_id TEXT NOT NULL DEFAULT '';
ALTER TABLE generated_documents ADD COLUMN agent_run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL;
ALTER TABLE applications ADD COLUMN agent_run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL;
ALTER TABLE daily_briefs ADD COLUMN agent_run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL;
ALTER TABLE audit_log ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';
```

(SQLite supports `ALTER TABLE ... ADD COLUMN`; the migration is `0002_agentic.sql`.)

## 3. Invariants

1. One active run per `(session_id, kind)`; a second request is rejected or queued.
2. A tool call row is written before the model sees the result; arguments/results are bounded and redacted.
3. An outbound tool cannot execute unless:
   - its `agent_tool_calls.status` is `interrupted` or `ok` from a resolved approval;
   - the linked approval is `approved` and payload-hash-current;
   - a human actor decided.
4. An `agent_interrupts` row is open until resolved; resolving it resumes exactly one run.
5. An agent-created document/application/brief carries `agent_run_id`.
6. Agent memory is user-confirmed for preferences/constraints; unconfirmed memory is a proposal only.
7. Deleting a run does not delete its artifacts/approvals; it redacts message content and keeps IDs for audit. Delete-all removes everything.
8. A `waiting` run cannot execute tools; only the resume path can.
9. A `failed/budget_exceeded/cancelled` run cannot execute tools.
10. No private chain-of-thought is stored; only user-visible messages, tool calls/results, and final summaries.

## 4. Run state machine

```text
queued → running → succeeded
              ├→ waiting → running (resume) → succeeded
              ├→ failed
              ├→ cancelled
              └→ budget_exceeded
waiting → cancelled/expired
```

- `waiting` is entered on `ConfirmInterruptRail` or `AskUserRail`.
- Resume requires the open interrupt and a matching session.
- A stale `running` run on restart is reconciled to `failed` unless the runtime session is recoverable.

## 5. Tool-call state machine

```text
running → ok
       ├→ error
       ├→ interrupted → (approval/question) → ok|denied
       └→ denied
```

`interrupted` is not a success; the tool has not executed. The UI shows that explicitly.

## 6. Query patterns

- Today: latest `agent_runs` of kind `daily_brief`, latest brief, pending approvals, follow-ups, interviews.
- Agent console: runs by `created_at`; run detail joins messages/tool calls/interrupts/artifacts.
- Trace: `agent_tool_calls` ordered by `started_at`; citations decoded.
- Evidence: approval/document/application link back to `agent_run_id` and `tool_call_id`.
- Audit: filter by `agent_run_id`.

Indexes:

```sql
CREATE INDEX idx_agent_runs_status ON agent_runs(status, created_at DESC);
CREATE INDEX idx_agent_runs_kind ON agent_runs(kind, created_at DESC);
CREATE INDEX idx_agent_messages_run ON agent_messages(run_id, created_at);
CREATE INDEX idx_agent_tool_calls_run ON agent_tool_calls(run_id, started_at);
CREATE INDEX idx_agent_interrupts_run ON agent_interrupts(run_id, status);
CREATE INDEX idx_agent_artifacts_run ON agent_artifacts(run_id);
CREATE INDEX idx_agent_artifacts_entity ON agent_artifacts(entity_type, entity_id);
```

## 7. Retention and privacy

- Agent messages/traces: default 90 days (configurable); approvals/audit kept longer.
- Model provider metadata stored; prompts/completions not stored beyond the message content the user sees.
- Tool results may contain job text/contact info; bounded and redacted; export/delete applies.
- Agent memory is local; no telemetry; user can reset learning.

## 8. SQLite/Postgres

- Same portable schema. `ALTER TABLE ADD COLUMN` works on both.
- No FTS; search uses LIKE/indexes.
- Agent runs are high-write; SQLite WAL + one process default; Postgres experimental.

## 9. Demo data

`scout init --demo` seeds a complete fictional graph plus one pre-recorded `agent_run` (messages/tool calls/interrupt/artifacts) so the Agent console and trace are explorable without a model call. The demo run is labelled and removable.
