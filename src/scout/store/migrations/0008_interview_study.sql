-- A small study plan tied to one interview: topics, resources, and confidence.

CREATE TABLE IF NOT EXISTS interview_study_topics (
  id TEXT PRIMARY KEY,
  interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL DEFAULT 0,
  title TEXT NOT NULL,
  why TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo',
  confidence INTEGER NOT NULL DEFAULT 0,
  resources_json TEXT NOT NULL DEFAULT '[]',
  practice TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_interview_study ON interview_study_topics(interview_id, seq);
