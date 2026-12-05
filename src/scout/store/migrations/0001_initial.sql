-- Scout schema 0001. Portable types; no forward foreign-key references.
-- IDs are prefixed ULIDs (TEXT). Timestamps are ISO-8601 UTC strings.

CREATE TABLE meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE profile (
  id TEXT PRIMARY KEY,
  full_name TEXT NOT NULL,
  headline TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  timezone TEXT NOT NULL DEFAULT 'UTC',
  linkedin_url TEXT NOT NULL DEFAULT '',
  github_url TEXT NOT NULL DEFAULT '',
  website TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE profile_preferences (
  profile_id TEXT PRIMARY KEY REFERENCES profile(id) ON DELETE CASCADE,
  target_roles_json TEXT NOT NULL DEFAULT '[]',
  seniority_json TEXT NOT NULL DEFAULT '[]',
  locations_json TEXT NOT NULL DEFAULT '[]',
  remote_modes_json TEXT NOT NULL DEFAULT '[]',
  employment_types_json TEXT NOT NULL DEFAULT '[]',
  min_salary REAL,
  salary_currency TEXT NOT NULL DEFAULT '',
  languages_json TEXT NOT NULL DEFAULT '[]',
  industries_avoid_json TEXT NOT NULL DEFAULT '[]',
  company_sizes_json TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL
);

CREATE TABLE profile_constraints (
  profile_id TEXT PRIMARY KEY REFERENCES profile(id) ON DELETE CASCADE,
  work_authorization_json TEXT NOT NULL DEFAULT '[]',
  needs_visa_countries_json TEXT NOT NULL DEFAULT '[]',
  relocation TEXT NOT NULL DEFAULT 'none',
  max_commute_minutes INTEGER,
  notice_period_days INTEGER,
  availability_date TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);

CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  filename TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  size_bytes INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  text_content TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE cv_bases (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
  content_md TEXT NOT NULL,
  is_default INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE facts (
  id TEXT PRIMARY KEY,
  profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
  parent_id TEXT REFERENCES facts(id) ON DELETE SET NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  organization TEXT NOT NULL DEFAULT '',
  role TEXT NOT NULL DEFAULT '',
  start_date TEXT NOT NULL DEFAULT '',
  end_date TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  metric TEXT NOT NULL DEFAULT '',
  scope TEXT NOT NULL DEFAULT '',
  evidence TEXT NOT NULL DEFAULT '',
  source_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
  source_quote TEXT NOT NULL DEFAULT '',
  source_offset INTEGER,
  verified INTEGER NOT NULL DEFAULT 0 CHECK(verified IN (0,1)),
  tags_json TEXT NOT NULL DEFAULT '[]',
  sort_order INTEGER NOT NULL DEFAULT 0,
  archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE job_sources (
  id TEXT PRIMARY KEY,
  slug TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  adapter TEXT NOT NULL,
  pack TEXT NOT NULL,
  country_codes_json TEXT NOT NULL DEFAULT '[]',
  mode TEXT NOT NULL,
  compliance TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
  base_url TEXT NOT NULL DEFAULT '',
  config_json TEXT NOT NULL DEFAULT '{}',
  credential_ref TEXT NOT NULL DEFAULT '',
  rate_limit_per_minute INTEGER NOT NULL DEFAULT 30,
  notes TEXT NOT NULL DEFAULT '',
  health TEXT NOT NULL DEFAULT 'ok',
  consecutive_failures INTEGER NOT NULL DEFAULT 0,
  user_modified INTEGER NOT NULL DEFAULT 0 CHECK(user_modified IN (0,1)),
  last_run_at TEXT,
  last_success_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE job_source_runs (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES job_sources(id) ON DELETE CASCADE,
  trigger TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL,
  fetched INTEGER NOT NULL DEFAULT 0,
  normalized INTEGER NOT NULL DEFAULT 0,
  inserted INTEGER NOT NULL DEFAULT 0,
  updated INTEGER NOT NULL DEFAULT 0,
  duplicates INTEGER NOT NULL DEFAULT 0,
  errors_json TEXT NOT NULL DEFAULT '[]',
  catch_up INTEGER NOT NULL DEFAULT 0 CHECK(catch_up IN (0,1)),
  reason TEXT NOT NULL DEFAULT ''
);

CREATE TABLE jobs (
  id TEXT PRIMARY KEY,
  canonical_key TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL,
  company TEXT NOT NULL,
  company_slug TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT '',
  remote_mode TEXT NOT NULL DEFAULT 'unknown',
  employment_type TEXT NOT NULL DEFAULT 'unknown',
  seniority TEXT NOT NULL DEFAULT 'unknown',
  description_md TEXT NOT NULL DEFAULT '',
  description_text TEXT NOT NULL DEFAULT '',
  language TEXT NOT NULL DEFAULT '',
  salary_min REAL,
  salary_max REAL,
  salary_currency TEXT NOT NULL DEFAULT '',
  salary_period TEXT NOT NULL DEFAULT '',
  visa_sponsorship TEXT NOT NULL DEFAULT 'unknown',
  url TEXT NOT NULL,
  apply_url TEXT NOT NULL DEFAULT '',
  posted_at TEXT,
  expires_at TEXT,
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  fingerprint TEXT NOT NULL DEFAULT '',
  merged_into TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  raw_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE job_aliases (
  alias_key TEXT PRIMARY KEY,
  canonical_job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL
);

CREATE TABLE job_origins (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  source_id TEXT NOT NULL REFERENCES job_sources(id) ON DELETE CASCADE,
  external_id TEXT NOT NULL,
  url TEXT NOT NULL,
  raw_json TEXT NOT NULL DEFAULT '{}',
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  UNIQUE(source_id, external_id)
);

CREATE TABLE job_requirements (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  text TEXT NOT NULL,
  skill TEXT NOT NULL DEFAULT '',
  quote TEXT NOT NULL,
  section TEXT NOT NULL DEFAULT '',
  offset INTEGER NOT NULL DEFAULT 0,
  weight REAL NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE job_user_state (
  job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
  inbox_state TEXT NOT NULL DEFAULT 'new',
  feedback TEXT NOT NULL DEFAULT '',
  feedback_reason TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);

CREATE TABLE matches (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  score INTEGER NOT NULL,
  potential INTEGER NOT NULL DEFAULT 0,
  verdict TEXT NOT NULL,
  components_json TEXT NOT NULL DEFAULT '[]',
  must_have_pass INTEGER NOT NULL DEFAULT 1 CHECK(must_have_pass IN (0,1)),
  blocked_reason TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  matcher TEXT NOT NULL DEFAULT 'rules-v1',
  created_at TEXT NOT NULL,
  UNIQUE(job_id, profile_id, version)
);

CREATE TABLE match_evidence (
  id TEXT PRIMARY KEY,
  match_id TEXT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
  requirement_id TEXT REFERENCES job_requirements(id) ON DELETE SET NULL,
  kind TEXT NOT NULL,
  polarity TEXT NOT NULL,
  job_quote TEXT NOT NULL DEFAULT '',
  job_section TEXT NOT NULL DEFAULT '',
  fact_id TEXT REFERENCES facts(id) ON DELETE SET NULL,
  fact_quote TEXT NOT NULL DEFAULT '',
  weight REAL NOT NULL DEFAULT 0,
  explanation TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE match_feedback (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  signal TEXT NOT NULL,
  reasons_json TEXT NOT NULL DEFAULT '[]',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE match_overrides (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  requirement_id TEXT NOT NULL REFERENCES job_requirements(id) ON DELETE CASCADE,
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  UNIQUE(job_id, requirement_id)
);

CREATE TABLE applications (
  id TEXT PRIMARY KEY,
  job_id TEXT UNIQUE NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  state TEXT NOT NULL DEFAULT 'discovered',
  channel TEXT NOT NULL DEFAULT '',
  salary_expectation TEXT NOT NULL DEFAULT '',
  confirmation_ref TEXT NOT NULL DEFAULT '',
  next_action TEXT NOT NULL DEFAULT '',
  next_action_at TEXT,
  deadline_at TEXT,
  notes TEXT NOT NULL DEFAULT '',
  closed_reason TEXT NOT NULL DEFAULT '',
  applied_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE generated_documents (
  id TEXT PRIMARY KEY,
  job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  content_md TEXT NOT NULL,
  content_html TEXT NOT NULL DEFAULT '',
  base_cv_id TEXT REFERENCES cv_bases(id) ON DELETE SET NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  version INTEGER NOT NULL DEFAULT 1,
  previous_id TEXT REFERENCES generated_documents(id) ON DELETE SET NULL,
  content_sha256 TEXT NOT NULL DEFAULT '',
  diff_sha256 TEXT NOT NULL DEFAULT '',
  frozen_at TEXT,
  model_provider TEXT NOT NULL DEFAULT 'rules',
  model_name TEXT NOT NULL DEFAULT '',
  prompt_version TEXT NOT NULL DEFAULT '',
  diff_json TEXT NOT NULL DEFAULT '{}',
  approval_id TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  approved_at TEXT,
  exported_at TEXT
);

CREATE TABLE document_claims (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES generated_documents(id) ON DELETE CASCADE,
  section TEXT NOT NULL,
  text TEXT NOT NULL,
  validation TEXT NOT NULL DEFAULT 'needs_review',
  source_quotes_json TEXT NOT NULL DEFAULT '[]',
  sort_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE document_claim_facts (
  claim_id TEXT NOT NULL REFERENCES document_claims(id) ON DELETE CASCADE,
  fact_id TEXT NOT NULL REFERENCES facts(id) ON DELETE RESTRICT,
  quote TEXT NOT NULL DEFAULT '',
  fact_updated_at TEXT NOT NULL DEFAULT '',
  PRIMARY KEY(claim_id, fact_id)
);

CREATE TABLE document_claim_confirmations (
  claim_id TEXT PRIMARY KEY REFERENCES document_claims(id) ON DELETE CASCADE,
  actor TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  confirmed_at TEXT NOT NULL,
  request_id TEXT NOT NULL DEFAULT ''
);

CREATE TABLE approvals (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  title TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL,
  preview_md TEXT NOT NULL DEFAULT '',
  risk_notes_json TEXT NOT NULL DEFAULT '[]',
  payload_hash TEXT NOT NULL,
  requested_by TEXT NOT NULL,
  job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
  document_id TEXT REFERENCES generated_documents(id) ON DELETE SET NULL,
  expires_at TEXT,
  created_at TEXT NOT NULL,
  decided_at TEXT,
  decided_by TEXT,
  decision_note TEXT NOT NULL DEFAULT '',
  executed_at TEXT,
  execution_result_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE document_exports (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES generated_documents(id) ON DELETE CASCADE,
  format TEXT NOT NULL,
  file_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  approval_id TEXT REFERENCES approvals(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE application_events (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  from_state TEXT NOT NULL DEFAULT '',
  to_state TEXT NOT NULL DEFAULT '',
  action TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL,
  meta_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE application_documents (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  document_id TEXT NOT NULL REFERENCES generated_documents(id) ON DELETE RESTRICT,
  role TEXT NOT NULL,
  version INTEGER NOT NULL,
  sent_at TEXT NOT NULL,
  channel TEXT NOT NULL,
  file_path TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL DEFAULT '',
  approval_id TEXT REFERENCES approvals(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE application_contacts (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE follow_ups (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  due_at TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'follow_up',
  status TEXT NOT NULL DEFAULT 'pending',
  note TEXT NOT NULL DEFAULT '',
  approval_id TEXT REFERENCES approvals(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  completed_at TEXT
);

CREATE TABLE interviews (
  id TEXT PRIMARY KEY,
  application_id TEXT REFERENCES applications(id) ON DELETE CASCADE,
  job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE,
  stage TEXT NOT NULL,
  scheduled_at TEXT,
  duration_minutes INTEGER NOT NULL DEFAULT 45,
  format TEXT NOT NULL DEFAULT 'video',
  location TEXT NOT NULL DEFAULT '',
  interviewer_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'scheduled',
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE interview_questions (
  id TEXT PRIMARY KEY,
  interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
  category TEXT NOT NULL,
  question TEXT NOT NULL,
  why TEXT NOT NULL DEFAULT '',
  suggested_answer_md TEXT NOT NULL DEFAULT '',
  fact_ids_json TEXT NOT NULL DEFAULT '[]',
  source TEXT NOT NULL DEFAULT 'generated',
  sort_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE star_stories (
  id TEXT PRIMARY KEY,
  interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  situation TEXT NOT NULL,
  task TEXT NOT NULL,
  action TEXT NOT NULL,
  result TEXT NOT NULL,
  fact_ids_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE company_research (
  id TEXT PRIMARY KEY,
  job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE,
  company TEXT NOT NULL,
  content_md TEXT NOT NULL DEFAULT '',
  sources_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE email_messages (
  id TEXT PRIMARY KEY,
  application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
  job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  direction TEXT NOT NULL,
  subject TEXT NOT NULL DEFAULT '',
  from_addr TEXT NOT NULL DEFAULT '',
  to_addr TEXT NOT NULL DEFAULT '',
  body_text TEXT NOT NULL DEFAULT '',
  snippet TEXT NOT NULL DEFAULT '',
  received_at TEXT NOT NULL,
  external_id TEXT NOT NULL DEFAULT '',
  thread_id TEXT NOT NULL DEFAULT '',
  matched INTEGER NOT NULL DEFAULT 0 CHECK(matched IN (0,1)),
  created_at TEXT NOT NULL
);

CREATE TABLE daily_briefs (
  id TEXT PRIMARY KEY,
  brief_date TEXT UNIQUE NOT NULL,
  content_md TEXT NOT NULL,
  data_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE job_runs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  scheduled_for TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  status TEXT NOT NULL,
  catch_up INTEGER NOT NULL DEFAULT 0 CHECK(catch_up IN (0,1)),
  detail_json TEXT NOT NULL DEFAULT '{}',
  error TEXT NOT NULL DEFAULT '',
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE worker_leases (
  id TEXT PRIMARY KEY CHECK(id = 'worker'),
  holder TEXT NOT NULL,
  heartbeat_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

CREATE TABLE idempotency_keys (
  scope TEXT NOT NULL,
  key TEXT NOT NULL,
  request_hash TEXT NOT NULL,
  status_code INTEGER NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  PRIMARY KEY(scope, key)
);

CREATE TABLE secrets (
  name TEXT PRIMARY KEY,
  ciphertext TEXT NOT NULL,
  hint TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE audit_log (
  id TEXT PRIMARY KEY,
  at TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  summary TEXT NOT NULL,
  data_json TEXT NOT NULL DEFAULT '{}',
  request_id TEXT NOT NULL DEFAULT ''
);

CREATE TABLE model_calls (
  id TEXT PRIMARY KEY,
  at TEXT NOT NULL,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  purpose TEXT NOT NULL,
  prompt_hash TEXT NOT NULL,
  input_tokens INTEGER NOT NULL DEFAULT 0,
  output_tokens INTEGER NOT NULL DEFAULT 0,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL
);

CREATE INDEX idx_facts_profile_kind ON facts(profile_id, kind, archived);
CREATE INDEX idx_facts_parent ON facts(parent_id);
CREATE INDEX idx_jobs_status_posted ON jobs(status, posted_at DESC);
CREATE INDEX idx_jobs_company ON jobs(company_slug);
CREATE INDEX idx_jobs_fingerprint ON jobs(fingerprint);
CREATE INDEX idx_job_aliases_canonical ON job_aliases(canonical_job_id);
CREATE INDEX idx_job_origins_job ON job_origins(job_id);
CREATE INDEX idx_requirements_job ON job_requirements(job_id, kind);
CREATE INDEX idx_matches_job_created ON matches(job_id, created_at DESC);
CREATE INDEX idx_match_evidence_match ON match_evidence(match_id, polarity);
CREATE INDEX idx_generated_documents_job ON generated_documents(job_id, kind, created_at DESC);
CREATE INDEX idx_claims_document ON document_claims(document_id, sort_order);
CREATE INDEX idx_approvals_status ON approvals(status, created_at DESC);
CREATE INDEX idx_applications_state ON applications(state, updated_at DESC);
CREATE INDEX idx_events_application ON application_events(application_id, created_at);
CREATE INDEX idx_followups_due ON follow_ups(status, due_at);
CREATE INDEX idx_interviews_scheduled ON interviews(status, scheduled_at);
CREATE INDEX idx_email_external ON email_messages(external_id);
CREATE INDEX idx_audit_entity ON audit_log(entity_type, entity_id, at DESC);
CREATE INDEX idx_runs_kind_scheduled ON job_runs(kind, scheduled_for DESC);
CREATE INDEX idx_source_runs_source ON job_source_runs(source_id, started_at DESC);
CREATE INDEX idx_idempotency_expiry ON idempotency_keys(expires_at);
