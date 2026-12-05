-- One row per study repetition, so progress has a history and not just a status.

CREATE TABLE IF NOT EXISTS interview_study_reviews (
  id TEXT PRIMARY KEY,
  topic_id TEXT NOT NULL REFERENCES interview_study_topics(id) ON DELETE CASCADE,
  interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
  result TEXT NOT NULL,
  confidence INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_study_reviews ON interview_study_reviews(topic_id, created_at);
