-- Offers for comparing and negotiating at the end of the search.

CREATE TABLE IF NOT EXISTS offers (
  id TEXT PRIMARY KEY,
  application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
  job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  company TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  currency TEXT NOT NULL DEFAULT 'ILS',
  base_salary REAL NOT NULL DEFAULT 0,
  bonus REAL NOT NULL DEFAULT 0,
  equity_value REAL NOT NULL DEFAULT 0,
  equity_years INTEGER NOT NULL DEFAULT 4,
  period TEXT NOT NULL DEFAULT 'month',
  remote_mode TEXT NOT NULL DEFAULT 'unknown',
  commute_minutes INTEGER,
  growth_score INTEGER NOT NULL DEFAULT 3,
  risk_score INTEGER NOT NULL DEFAULT 3,
  notes TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_offers_status ON offers(status, created_at DESC);
