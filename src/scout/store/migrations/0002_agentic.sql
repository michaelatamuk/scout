-- Agent runtime tables and run links (v2).

CREATE TABLE agent_runs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  goal TEXT NOT NULL,
  status TEXT NOT NULL,
  trigger TEXT NOT NULL,
  session_id TEXT NOT NULL,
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
  role TEXT NOT NULL,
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
  status TEXT NOT NULL,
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
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  created_at TEXT NOT NULL,
  resolved_at TEXT,
  response_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE agent_artifacts (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  path TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE agent_memory (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL,
  key TEXT NOT NULL,
  value_json TEXT NOT NULL,
  evidence_json TEXT NOT NULL DEFAULT '[]',
  user_confirmed INTEGER NOT NULL DEFAULT 0 CHECK(user_confirmed IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(scope, key)
);

ALTER TABLE approvals ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';
ALTER TABLE approvals ADD COLUMN tool_call_id TEXT NOT NULL DEFAULT '';
ALTER TABLE generated_documents ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';
ALTER TABLE applications ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';
ALTER TABLE daily_briefs ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';
ALTER TABLE audit_log ADD COLUMN agent_run_id TEXT NOT NULL DEFAULT '';

CREATE INDEX idx_agent_runs_status ON agent_runs(status, created_at DESC);
CREATE INDEX idx_agent_runs_kind ON agent_runs(kind, created_at DESC);
CREATE INDEX idx_agent_messages_run ON agent_messages(run_id, created_at);
CREATE INDEX idx_agent_tool_calls_run ON agent_tool_calls(run_id, started_at);
CREATE INDEX idx_agent_interrupts_run ON agent_interrupts(run_id, status);
CREATE INDEX idx_agent_artifacts_run ON agent_artifacts(run_id);
CREATE INDEX idx_agent_artifacts_entity ON agent_artifacts(entity_type, entity_id);
CREATE INDEX idx_approvals_agent_run ON approvals(agent_run_id);
CREATE INDEX idx_documents_agent_run ON generated_documents(agent_run_id);
CREATE INDEX idx_applications_agent_run ON applications(agent_run_id);
