# 06 — Domain model and data schema

**Status:** planning baseline; this is the contract the implementation follows
**Database:** SQLite (default) or Postgres (optional), raw SQL, no ORM
**IDs:** text, prefixed ULID (`job_01J...`), sortable and opaque
**Timestamps:** UTC ISO-8601 with seconds (`2026-12-05T09:30:00+00:00`), generated in Python
**Booleans:** integer `0`/`1` for portability
**JSON:** text columns, parsed at the repository boundary

## 1. Aggregate map

```text
Profile ──< Facts ──< Claim links >── Document claims >── Generated documents
   │                                                          │
   ├──< Preferences / Constraints                              │
   ├──< CV bases                                              │
   │                                                          │
Sources ──< Source runs                                        │
   │                                                          │
   └──< Job origins >── Jobs ──< Requirements                  │
                          │  ├──< Matches ──< Match evidence    │
                          │  ├──< User state                    │
                          │  └──< Applications ──< Events       │
                          │        ├──< Application documents ──┘
                          │        ├──< Contacts
                          │        ├──< Follow-ups
                          │        └──< Interviews ──< Questions / STAR stories
                          │
                          └──< Company research

Approvals ──> Generated documents / Applications / Outbound execution
Audit log, model calls, runs, leases, settings, secrets
```

## 2. Invariants

1. A fact belongs to the single profile and may reference one source document. A fact's `source_quote`, when present, must be a substring of the document text (validated on import).
2. A generated document is immutable once `approved` or `exported`; edits create a new version linked to `previous_id`.
3. Every document claim has at least one `document_claim_facts` row. A claim with zero facts cannot be approved.
4. A claim's `validation` is one of `grounded`, `needs_review`, `rejected`; the column default is `needs_review`. Only `grounded` and explicitly confirmed `needs_review` claims are allowed in an approved document. Confirmation is persisted in `document_claim_confirmations` with actor/time/note.
5. One application per job (`UNIQUE(job_id)`). Illegal state transitions fail with `409`.
6. An application cannot enter `applied` without at least one exported document and an `executed` approval of kind `export_document` or `submit_application`.
7. An approval payload hash is computed over canonical JSON (sorted keys, no whitespace) of `{kind, payload}`. The payload includes each document's `content_sha256` and `diff_sha256`; documents freeze (`frozen_at`) when an approval is requested. Execution recomputes the hash and the document content hash and refuses on mismatch.
8. Only a human actor (`user`, `cli-user`, `web-user`) may decide an approval. Actor strings matching agent names (`agent`, `model`, `worker`, `system`, `scout`) are refused for decisions.
9. A job has at least one origin while active. Duplicate merges preserve all origins and the earliest `first_seen_at`; `job_aliases` maps a merged key to the canonical job so a later duplicate does not create a third row. Deleting a source removes its origins but does not delete the job; a job with no live origin becomes `stale`.
10. A source with `compliance=assisted|manual` can never be scheduled for automatic fetch; attempting it is a validation error. Sources can set `allow_manual_fetch=false` (LinkedIn, Indeed, restricted boards); the manual importer then stores the URL and user-pasted text without making an HTTP request.
11. A job is never deleted when a source disappears; it is marked `stale` after a grace period.
12. Secrets are never returned by the API; only name, hint, and update timestamp.

## 3. Enumerations

| Enum | Values |
|---|---|
| `FactKind` | `experience`, `achievement`, `skill`, `education`, `project`, `language`, `certification`, `other` |
| `JobStatus` | `open`, `stale`, `closed`, `unknown` |
| `InboxState` | `new`, `shortlisted`, `hidden`, `archived` |
| `RemoteMode` | `onsite`, `hybrid`, `remote`, `unknown` |
| `EmploymentType` | `full_time`, `part_time`, `contract`, `internship`, `freelance`, `unknown` |
| `Seniority` | `intern`, `junior`, `mid`, `senior`, `staff`, `principal`, `lead`, `manager`, `director`, `unknown` |
| `SourceMode` | `api`, `rss`, `email`, `assisted`, `manual` |
| `Compliance` | `allowed`, `credentialed`, `assisted`, `manual` |
| `SourceHealth` | `ok`, `degraded`, `needs_credential`, `blocked`, `disabled`, `assisted` |
| `RunStatus` | `running`, `ok`, `partial`, `failed`, `cancelled` |
| `MatchVerdict` | `strong`, `good`, `stretch`, `poor`, `blocked` |
| `EvidencePolarity` | `support`, `gap`, `risk`, `neutral` |
| `EvidenceKind` | `must_have`, `nice_to_have`, `responsibility`, `skill`, `seniority`, `location`, `salary`, `language`, `authorization`, `industry`, `visa`, `negative` |
| `DocumentKind` | `cv`, `cover_letter`, `answer`, `other` |
| `DocumentStatus` | `draft`, `approved`, `exported`, `superseded` |
| `ClaimValidation` | `grounded`, `needs_review`, `rejected` |
| `ApprovalKind` | `submit_application`, `send_email`, `export_document`, `share_document` |
| `ApprovalStatus` | `pending`, `approved`, `rejected`, `executed`, `failed`, `expired` |
| `ApplicationState` | `discovered`, `shortlisted`, `tailoring`, `approved`, `applied`, `screening`, `interview`, `offer`, `rejected`, `withdrawn` |
| `FollowUpStatus` | `pending`, `done`, `dismissed` |
| `InterviewStatus` | `scheduled`, `completed`, `cancelled`, `no_show` |
| `WorkerRunStatus` | `running`, `ok`, `failed`, `skipped`, `cancelled` |

## 4. State machines

### 4.1 Application

```text
discovered ──> shortlisted ──> tailoring ──> approved ──> applied
    │               │              │             │            │
    │               │              └──> shortlisted           ├──> screening ──> interview ──> offer
    │               │                                         │         │            │
    │               └──> withdrawn                            │         └──> rejected│
    └──> withdrawn                                            ├──> rejected          └──> withdrawn
                                                              └──> withdrawn
```

Allowed transitions (target ← sources):

| Target | Allowed from |
|---|---|
| `shortlisted` | `discovered`, `tailoring` |
| `tailoring` | `shortlisted` |
| `approved` | `tailoring` |
| `applied` | `approved` |
| `screening` | `applied` |
| `interview` | `applied`, `screening` |
| `offer` | `interview` |
| `rejected` | `applied`, `screening`, `interview` |
| `withdrawn` | any non-terminal state |
| `discovered` | (initial only; no transition back) |

Terminal: `offer`, `rejected`, `withdrawn`. An `offer` may be withdrawn (e.g., declined) only with a note; the UI treats `offer` as "decision pending" rather than fully terminal.

`applied` requires:
- at least one `application_documents` row with `sent_at` and a generated document in `exported` or `approved` status;
- an executed `approval` linked to the outbound action;
- a channel (`ats`, `email`, `manual`, `other`).

### 4.2 Approval

```text
pending ──approve──> approved ──execute──> executed
   │                    │                    │
   ├──reject──> rejected│                    └──failure──> failed
   └──expire──> expired └──expire──> expired
```

- `approved` is a decision, not an execution.
- Execution is idempotent per approval; a second call returns the stored result.
- Payload mismatch → `409`, status unchanged.
- Agent decision → `403`.

### 4.3 Generated document

```text
draft ──approve──> approved ──export──> exported
  │                   │
  └──supersede──> superseded <──supersede──┘
```

Editing a draft updates in place only if no approval exists; otherwise a new version is created. Exported files are never rewritten; a new export is a new file/version.

## 5. Tables

### 5.1 System

```sql
meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)
schema_migrations(version INTEGER PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL)
settings(key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at TEXT NOT NULL)
secrets(name TEXT PRIMARY KEY, ciphertext TEXT NOT NULL, hint TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)
audit_log(id TEXT PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
          entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, summary TEXT NOT NULL,
          data_json TEXT NOT NULL DEFAULT '{}', request_id TEXT NOT NULL DEFAULT '')
model_calls(id TEXT PRIMARY KEY, at TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
            purpose TEXT NOT NULL, prompt_hash TEXT NOT NULL, input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0, latency_ms INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL)
```

### 5.2 Profile

```sql
profile(id TEXT PRIMARY KEY, full_name TEXT NOT NULL, headline TEXT NOT NULL DEFAULT '',
        email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
        location TEXT NOT NULL DEFAULT '', country TEXT NOT NULL DEFAULT '',
        timezone TEXT NOT NULL DEFAULT 'UTC', linkedin_url TEXT NOT NULL DEFAULT '',
        github_url TEXT NOT NULL DEFAULT '', website TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

profile_preferences(profile_id TEXT PRIMARY KEY REFERENCES profile(id) ON DELETE CASCADE,
        target_roles_json TEXT NOT NULL DEFAULT '[]', seniority_json TEXT NOT NULL DEFAULT '[]',
        locations_json TEXT NOT NULL DEFAULT '[]', remote_modes_json TEXT NOT NULL DEFAULT '[]',
        employment_types_json TEXT NOT NULL DEFAULT '[]', min_salary REAL,
        salary_currency TEXT NOT NULL DEFAULT '', languages_json TEXT NOT NULL DEFAULT '[]',
        industries_avoid_json TEXT NOT NULL DEFAULT '[]', company_sizes_json TEXT NOT NULL DEFAULT '[]',
        updated_at TEXT NOT NULL)

profile_constraints(profile_id TEXT PRIMARY KEY REFERENCES profile(id) ON DELETE CASCADE,
        work_authorization_json TEXT NOT NULL DEFAULT '[]', needs_visa_countries_json TEXT NOT NULL DEFAULT '[]',
        relocation TEXT NOT NULL DEFAULT 'none', max_commute_minutes INTEGER,
        notice_period_days INTEGER, availability_date TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL)
```

`target_roles_json` is a list of `{title, aliases, weight}`. `languages_json` is a list of `{name, level}` where level ∈ `basic|conversational|professional|fluent|native`. `work_authorization_json` is a list of ISO country codes where the user can work without sponsorship. `relocation` ∈ `none|within_country|international|unknown`.

### 5.3 Evidence base

```sql
documents(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, filename TEXT NOT NULL,
          mime_type TEXT NOT NULL, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL,
          storage_path TEXT NOT NULL, text_content TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

cv_bases(id TEXT PRIMARY KEY, name TEXT NOT NULL, document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
         content_md TEXT NOT NULL, is_default INTEGER NOT NULL DEFAULT 0,
         created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

facts(id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
      parent_id TEXT REFERENCES facts(id) ON DELETE SET NULL,
      kind TEXT NOT NULL, title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
      organization TEXT NOT NULL DEFAULT '', role TEXT NOT NULL DEFAULT '',
      start_date TEXT NOT NULL DEFAULT '', end_date TEXT NOT NULL DEFAULT '',
      location TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
      metric TEXT NOT NULL DEFAULT '', scope TEXT NOT NULL DEFAULT '',
      evidence TEXT NOT NULL DEFAULT '', source_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
      source_quote TEXT NOT NULL DEFAULT '', source_offset INTEGER,
      verified INTEGER NOT NULL DEFAULT 0, tags_json TEXT NOT NULL DEFAULT '[]',
      sort_order INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL)
```

The fact is the unit of truth. Examples:

- `kind=experience`: title = role, organization = company, dates, location, detail = scope.
- `kind=achievement`: parent_id = experience, title = short label, detail = achievement text, metric/scope/evidence.
- `kind=skill`: title = skill, detail = context/level, tags = category.
- `kind=education|certification|project|language`: kind-specific fields; `url` for project/certificate.

### 5.4 Sources and jobs

```sql
job_sources(id TEXT PRIMARY KEY, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            adapter TEXT NOT NULL, pack TEXT NOT NULL, country_codes_json TEXT NOT NULL DEFAULT '[]',
            mode TEXT NOT NULL, compliance TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0,
            base_url TEXT NOT NULL DEFAULT '', config_json TEXT NOT NULL DEFAULT '{}',
            credential_ref TEXT NOT NULL DEFAULT '', rate_limit_per_minute INTEGER NOT NULL DEFAULT 30,
            notes TEXT NOT NULL DEFAULT '', health TEXT NOT NULL DEFAULT 'ok',
            consecutive_failures INTEGER NOT NULL DEFAULT 0, user_modified INTEGER NOT NULL DEFAULT 0,
            last_run_at TEXT, last_success_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

job_source_runs(id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES job_sources(id) ON DELETE CASCADE,
                trigger TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT,
                status TEXT NOT NULL, fetched INTEGER NOT NULL DEFAULT 0,
                normalized INTEGER NOT NULL DEFAULT 0, inserted INTEGER NOT NULL DEFAULT 0,
                updated INTEGER NOT NULL DEFAULT 0, duplicates INTEGER NOT NULL DEFAULT 0,
                errors_json TEXT NOT NULL DEFAULT '[]', catch_up INTEGER NOT NULL DEFAULT 0,
                reason TEXT NOT NULL DEFAULT '')

jobs(id TEXT PRIMARY KEY, canonical_key TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
     company TEXT NOT NULL, company_slug TEXT NOT NULL DEFAULT '',
     location TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '',
     country TEXT NOT NULL DEFAULT '', remote_mode TEXT NOT NULL DEFAULT 'unknown',
     employment_type TEXT NOT NULL DEFAULT 'unknown', seniority TEXT NOT NULL DEFAULT 'unknown',
     description_md TEXT NOT NULL DEFAULT '', description_text TEXT NOT NULL DEFAULT '',
     language TEXT NOT NULL DEFAULT '', salary_min REAL, salary_max REAL,
     salary_currency TEXT NOT NULL DEFAULT '', salary_period TEXT NOT NULL DEFAULT '',
     visa_sponsorship TEXT NOT NULL DEFAULT 'unknown',
     url TEXT NOT NULL, apply_url TEXT NOT NULL DEFAULT '',
     posted_at TEXT, expires_at TEXT, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
     status TEXT NOT NULL DEFAULT 'open', fingerprint TEXT NOT NULL DEFAULT '',
     merged_into TEXT REFERENCES jobs(id) ON DELETE SET NULL,
     raw_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

job_origins(id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            source_id TEXT NOT NULL REFERENCES job_sources(id) ON DELETE CASCADE,
            external_id TEXT NOT NULL, url TEXT NOT NULL, raw_json TEXT NOT NULL DEFAULT '{}',
            first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
            UNIQUE(source_id, external_id))

job_requirements(id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
                 kind TEXT NOT NULL, text TEXT NOT NULL, skill TEXT NOT NULL DEFAULT '',
                 quote TEXT NOT NULL, section TEXT NOT NULL DEFAULT '', offset INTEGER NOT NULL DEFAULT 0,
                 weight REAL NOT NULL DEFAULT 1, created_at TEXT NOT NULL)

job_user_state(job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
               inbox_state TEXT NOT NULL DEFAULT 'new', feedback TEXT NOT NULL DEFAULT '',
               feedback_reason TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
               updated_at TEXT NOT NULL)

job_aliases(alias_key TEXT PRIMARY KEY, canonical_job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL)
```

`canonical_key = sha256(normalized_company + '\x1f' + normalized_title + '\x1f' + normalized_location)[:32]`. `fingerprint` is a token-set/fuzzy key used for near-duplicate detection; the merge decision is deterministic and audited.

### 5.5 Matching

```sql
matches(id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
        version INTEGER NOT NULL, score INTEGER NOT NULL, verdict TEXT NOT NULL,
        components_json TEXT NOT NULL, must_have_pass INTEGER NOT NULL DEFAULT 1,
        blocked_reason TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '',
        matcher TEXT NOT NULL DEFAULT 'rules-v1', created_at TEXT NOT NULL,
        UNIQUE(job_id, profile_id, version))

match_evidence(id TEXT PRIMARY KEY, match_id TEXT NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
               requirement_id TEXT REFERENCES job_requirements(id) ON DELETE SET NULL,
               kind TEXT NOT NULL, polarity TEXT NOT NULL,
               job_quote TEXT NOT NULL DEFAULT '', job_section TEXT NOT NULL DEFAULT '',
               fact_id TEXT REFERENCES facts(id) ON DELETE SET NULL,
               fact_quote TEXT NOT NULL DEFAULT '', weight REAL NOT NULL DEFAULT 0,
               explanation TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)

match_feedback(id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
               signal TEXT NOT NULL, reasons_json TEXT NOT NULL DEFAULT '[]',
               note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)
```

`components_json` shape:

```json
[
  {"key":"skills","label":"Skills","weight":35,"awarded":28,"max":35,
   "detail":"14 of 18 identified requirements supported"},
  {"key":"experience","label":"Experience","weight":20,"awarded":18,"max":20},
  {"key":"role","label":"Role","weight":10,"awarded":9,"max":10},
  {"key":"location","label":"Location","weight":15,"awarded":15,"max":15},
  {"key":"salary","label":"Salary","weight":10,"awarded":10,"max":10},
  {"key":"language","label":"Language","weight":5,"awarded":5,"max":5},
  {"key":"authorization","label":"Authorization","weight":5,"awarded":5,"max":5}
]
```

Awarded points are integers 0..max; the total is their sum. Verdict thresholds: ≥80 `strong`, 65–79 `good`, 45–64 `stretch`, <45 `poor`, hard blocker `blocked`. Missing must-haves cap the total at 49 (stretch) unless a hard constraint blocks.

### 5.6 Documents and claims

```sql
generated_documents(id TEXT PRIMARY KEY, job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
                    application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
                    kind TEXT NOT NULL, title TEXT NOT NULL,
                    content_md TEXT NOT NULL, content_html TEXT NOT NULL DEFAULT '',
                    base_cv_id TEXT REFERENCES cv_bases(id) ON DELETE SET NULL,
                    status TEXT NOT NULL DEFAULT 'draft', version INTEGER NOT NULL DEFAULT 1,
                    previous_id TEXT REFERENCES generated_documents(id) ON DELETE SET NULL,
                    content_sha256 TEXT NOT NULL DEFAULT '', diff_sha256 TEXT NOT NULL DEFAULT '',
                    frozen_at TEXT,
                    model_provider TEXT NOT NULL DEFAULT 'rules',
                    model_name TEXT NOT NULL DEFAULT '', prompt_version TEXT NOT NULL DEFAULT '',
                    diff_json TEXT NOT NULL DEFAULT '{}', approval_id TEXT,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    approved_at TEXT, exported_at TEXT)

document_claims(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES generated_documents(id) ON DELETE CASCADE,
                section TEXT NOT NULL, text TEXT NOT NULL, validation TEXT NOT NULL DEFAULT 'needs_review',
                source_quotes_json TEXT NOT NULL DEFAULT '[]', sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL)

document_claim_facts(claim_id TEXT NOT NULL REFERENCES document_claims(id) ON DELETE CASCADE,
                     fact_id TEXT NOT NULL REFERENCES facts(id) ON DELETE RESTRICT,
                     quote TEXT NOT NULL DEFAULT '', fact_updated_at TEXT NOT NULL DEFAULT '',
                     PRIMARY KEY(claim_id, fact_id))

document_claim_confirmations(claim_id TEXT PRIMARY KEY REFERENCES document_claims(id) ON DELETE CASCADE,
                             actor TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                             confirmed_at TEXT NOT NULL, request_id TEXT NOT NULL DEFAULT '')
```

### 5.7 Approvals and applications

```sql
approvals(id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
          title TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
          payload_json TEXT NOT NULL, preview_md TEXT NOT NULL DEFAULT '',
          risk_notes_json TEXT NOT NULL DEFAULT '[]', payload_hash TEXT NOT NULL,
          requested_by TEXT NOT NULL, job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
          application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
          document_id TEXT REFERENCES generated_documents(id) ON DELETE SET NULL,
          expires_at TEXT, created_at TEXT NOT NULL, decided_at TEXT, decided_by TEXT,
          decision_note TEXT NOT NULL DEFAULT '', executed_at TEXT,
          execution_result_json TEXT NOT NULL DEFAULT '{}')

applications(id TEXT PRIMARY KEY, job_id TEXT UNIQUE NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
             state TEXT NOT NULL DEFAULT 'discovered', channel TEXT NOT NULL DEFAULT '',
             salary_expectation TEXT NOT NULL DEFAULT '', confirmation_ref TEXT NOT NULL DEFAULT '',
             next_action TEXT NOT NULL DEFAULT '', next_action_at TEXT, deadline_at TEXT,
             notes TEXT NOT NULL DEFAULT '', closed_reason TEXT NOT NULL DEFAULT '',
             applied_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

application_events(id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
                   from_state TEXT NOT NULL DEFAULT '', to_state TEXT NOT NULL DEFAULT '',
                   action TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                   actor TEXT NOT NULL, meta_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)

application_documents(id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
                      document_id TEXT NOT NULL REFERENCES generated_documents(id) ON DELETE RESTRICT,
                      role TEXT NOT NULL, version INTEGER NOT NULL, sent_at TEXT NOT NULL,
                      channel TEXT NOT NULL, file_path TEXT NOT NULL DEFAULT '',
                      sha256 TEXT NOT NULL DEFAULT '', approval_id TEXT REFERENCES approvals(id) ON DELETE SET NULL,
                      created_at TEXT NOT NULL)

application_contacts(id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
                     name TEXT NOT NULL, role TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
                     phone TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
                     notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)

follow_ups(id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
           due_at TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'follow_up',
           status TEXT NOT NULL DEFAULT 'pending', note TEXT NOT NULL DEFAULT '',
           approval_id TEXT REFERENCES approvals(id) ON DELETE SET NULL,
           created_at TEXT NOT NULL, completed_at TEXT)
```

`applications` is created after `jobs`, but `generated_documents.application_id` references it; the migration creates `applications` before `generated_documents`, or the FK is added without enforcement. In SQLite, table creation order matters for FKs only if `foreign_keys=ON` and the referenced table does not exist at insert time; `CREATE TABLE` allows forward references. The schema file orders tables logically; implementation uses a single transaction.

### 5.8 Interviews

```sql
interviews(id TEXT PRIMARY KEY, application_id TEXT REFERENCES applications(id) ON DELETE CASCADE,
           job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE, stage TEXT NOT NULL,
           scheduled_at TEXT, duration_minutes INTEGER NOT NULL DEFAULT 45,
           format TEXT NOT NULL DEFAULT 'video', location TEXT NOT NULL DEFAULT '',
           interviewer_json TEXT NOT NULL DEFAULT '[]', status TEXT NOT NULL DEFAULT 'scheduled',
           notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

interview_questions(id TEXT PRIMARY KEY, interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
                    category TEXT NOT NULL, question TEXT NOT NULL, why TEXT NOT NULL DEFAULT '',
                    suggested_answer_md TEXT NOT NULL DEFAULT '',
                    fact_ids_json TEXT NOT NULL DEFAULT '[]', source TEXT NOT NULL DEFAULT 'generated',
                    sort_order INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)

star_stories(id TEXT PRIMARY KEY, interview_id TEXT NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
             title TEXT NOT NULL, situation TEXT NOT NULL, task TEXT NOT NULL,
             action TEXT NOT NULL, result TEXT NOT NULL, fact_ids_json TEXT NOT NULL DEFAULT '[]',
             created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

company_research(id TEXT PRIMARY KEY, job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE,
                 company TEXT NOT NULL, content_md TEXT NOT NULL DEFAULT '',
                 sources_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)

email_messages(id TEXT PRIMARY KEY, application_id TEXT REFERENCES applications(id) ON DELETE SET NULL,
               job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL, direction TEXT NOT NULL,
               subject TEXT NOT NULL DEFAULT '', from_addr TEXT NOT NULL DEFAULT '',
               to_addr TEXT NOT NULL DEFAULT '', body_text TEXT NOT NULL DEFAULT '',
               snippet TEXT NOT NULL DEFAULT '', received_at TEXT NOT NULL,
               external_id TEXT NOT NULL DEFAULT '', thread_id TEXT NOT NULL DEFAULT '',
               matched INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)
```

### 5.9 Operations

```sql
daily_briefs(id TEXT PRIMARY KEY, brief_date TEXT UNIQUE NOT NULL, content_md TEXT NOT NULL,
             data_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL)

job_runs(id TEXT PRIMARY KEY, kind TEXT NOT NULL, scheduled_for TEXT NOT NULL,
         started_at TEXT, finished_at TEXT, status TEXT NOT NULL,
         catch_up INTEGER NOT NULL DEFAULT 0, detail_json TEXT NOT NULL DEFAULT '{}',
         error TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)

worker_leases(id TEXT PRIMARY KEY CHECK(id = 'worker'), holder TEXT NOT NULL,
              heartbeat_at TEXT NOT NULL, expires_at TEXT NOT NULL)

idempotency_keys(scope TEXT NOT NULL, key TEXT NOT NULL, request_hash TEXT NOT NULL,
                 status_code INTEGER NOT NULL, response_json TEXT NOT NULL,
                 created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                 PRIMARY KEY(scope, key))
```

## 6. Indexes

```sql
CREATE INDEX idx_facts_profile_kind ON facts(profile_id, kind, archived);
CREATE INDEX idx_facts_parent ON facts(parent_id);
CREATE INDEX idx_jobs_status_posted ON jobs(status, posted_at DESC);
CREATE INDEX idx_jobs_company ON jobs(company_slug);
CREATE INDEX idx_jobs_fingerprint ON jobs(fingerprint);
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
CREATE INDEX idx_job_aliases_canonical ON job_aliases(canonical_job_id);
CREATE INDEX idx_idempotency_expiry ON idempotency_keys(expires_at);
```

High-value CHECK constraints (in the migration, not just docs): booleans in `0,1`; `match_evidence.polarity`; `approvals.status`; `applications.state`; `generated_documents.status`; `document_claims.validation`; `job_sources.mode/compliance`; `follow_ups.status`. SQLite and Postgres both accept these. Full enum validation also happens in the domain layer; CHECKs are a backstop.

SQLite-specific `FTS5` is not used in v1; job search uses normalized `LIKE` queries over title/company/description plus indexes. A future migration may add an FTS table guarded by dialect.

## 7. Repository boundaries

| Repository | Owns | Never does |
|---|---|---|
| `ProfileRepository` | profile, preferences, constraints | read jobs or approvals |
| `FactRepository` | facts, source documents, CV bases | compose documents |
| `JobRepository` | sources, runs, jobs, origins, requirements, user state | score or tailor |
| `MatchRepository` | matches, evidence, feedback | change jobs |
| `DocumentRepository` | generated docs, claims, claim-fact links | decide approvals |
| `ApplicationRepository` | applications, events, contacts, follow-ups, application documents | send anything |
| `ApprovalRepository` | approvals, decisions, execution result | execute side effects |
| `InterviewRepository` | interviews, questions, stories, research | read email |
| `OpsRepository` | settings, secrets, audit, model calls, briefs, runs, leases | domain decisions |

The application layer composes repositories inside a transaction. Domain functions are pure and receive plain data.

## 8. Data lifecycle

- **Import**: file stored under `files/<sha256>/<filename>`; document row; extracted facts proposed. Original file retained until user deletes the source document (facts keep quotes even if the file is removed).
- **Dedupe**: if a job matches an existing canonical job, insert a `job_origins` row and update `last_seen_at`; if fuzzy but not exact, record a merge proposal (P1) or deterministic merge with `merged_into` and audit. v1 uses deterministic canonical key + conservative fuzzy merge (same company + normalized title + same city) with an audit event.
- **Stale**: full successful source scan marks origins not seen for `stale_after_days` (default 21) as stale; jobs with no live origin become `stale`, not deleted.
- **Delete**: settings delete wipes DB/files/keys. Individual deletes are soft (`archived`, `superseded`) where audit matters; export/delete-all is hard.
- **Backup**: SQLite online backup API plus a manifest of files and hashes.

## 9. Postgres compatibility

The schema uses text IDs, text timestamps, integer booleans, `TEXT` JSON, and standard constraints, so the same migration files work on Postgres with two adaptations:

- placeholder translation (`?` → `%s`);
- SQLite connection pragmas only on the SQLite path.

`SqlDatabase` exposes `execute`, `executemany`, `executescript`, `query`, `query_one`, `transaction`, and `backup`. The Postgres implementation uses `psycopg` (optional extra `postgres`) with `dict_row`. Integration tests run on SQLite by default and on Postgres only when `SCOUT_TEST_POSTGRES` is set. If a future migration needs dialect-specific SQL, it ships as `NNNN_name.sqlite.sql` and `NNNN_name.postgres.sql`; the runner selects by dialect. v1 does not need this.

## 10. Seed data

`scout init` seeds:

- one profile placeholder (`id=profile_me`, empty fields) unless demo;
- the global and Israel source registry (disabled by default except demo/manual);
- settings defaults;
- one worker lease row is not seeded (acquired at runtime);
- demo mode seeds a complete graph with clearly marked `demo` source IDs and a sample CV.

Demo IDs are deterministic and prefixed `demo_` so they can be removed atomically.
