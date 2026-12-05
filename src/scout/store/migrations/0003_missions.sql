-- Mission-driven product tables.

CREATE TABLE missions (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  goal TEXT NOT NULL,
  success_criteria TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'proposed',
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
  owner TEXT NOT NULL DEFAULT 'agent',
  status TEXT NOT NULL DEFAULT 'pending',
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

CREATE INDEX idx_missions_status ON missions(status, priority, updated_at DESC);
CREATE INDEX idx_missions_type ON missions(type, updated_at DESC);
CREATE INDEX idx_mission_steps_mission ON mission_steps(mission_id, seq);
CREATE INDEX idx_mission_steps_due ON mission_steps(status, due_at);
CREATE INDEX idx_mission_events_mission ON mission_events(mission_id, at);
CREATE INDEX idx_mission_artifacts_mission ON mission_artifacts(mission_id);
CREATE INDEX idx_agent_runs_mission ON agent_runs(mission_id, created_at DESC);
CREATE INDEX idx_agent_suggestions_status ON agent_suggestions(status, created_at DESC);
CREATE INDEX idx_agent_commitments_due ON agent_commitments(status, due_at);
