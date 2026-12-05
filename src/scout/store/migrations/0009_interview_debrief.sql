-- Structured debrief after an interview. Thank-you drafts are generated on demand.

CREATE TABLE IF NOT EXISTS interview_debriefs (
  id TEXT PRIMARY KEY,
  interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
  went_well TEXT NOT NULL DEFAULT '',
  went_poorly TEXT NOT NULL DEFAULT '',
  questions_json TEXT NOT NULL DEFAULT '[]',
  next_step TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_interview_debriefs ON interview_debriefs(interview_id, created_at);
