# 04 — Feature specification

**Status:** planning baseline
**Scope:** first full version (not an MVP)
**Priority:** P0 = required for first full release; P1 = included but may be simpler; P2 = designed, deferred.

## 1. Product-level requirements

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| PL-1 | Single-user local product with no account or telemetry | P0 | Fresh install works with no signup; no outbound calls except configured sources/models; health shows telemetry off. |
| PL-2 | Three surfaces share one application layer | P0 | Web, CLI, and worker call the same use cases; no duplicated business rules. |
| PL-3 | Every outbound action requires an approval record | P0 | Tests assert no execution path bypasses `approvals`; payload hash rechecked at execution. |
| PL-4 | Every generated document claim links to evidence | P0 | Validator rejects claims without valid fact IDs; UI shows links; export metadata includes claims. |
| PL-5 | Country packs are data, not branches | P0 | Israel pack can be disabled; a second pack can be added without changing workflow code. |
| PL-6 | Works offline with demo data | P0 | `scout init --demo` creates profile, jobs, matches, documents, application, and interview without network. |
| PL-7 | Full export and delete | P0 | `scout export` writes JSON + files; settings delete removes DB/files/secrets after typed confirmation. |
| PL-8 | Accessible, responsive web GUI | P1 | Keyboard navigation, labels, focus, contrast, reduced motion; mobile layout usable; axe smoke passes. |

## 2. Onboarding and profile

### 2.1 First run

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| ON-1 | Create local data directory, database, encryption key, config | P0 | `scout init` is idempotent; permissions restricted where supported. |
| ON-2 | Guided setup: demo-first → identity → CV import (paste fallback) → preferences/constraints → sources | P0 | Completing setup produces a profile and at least one source; skip is allowed and resumable; the first Today is never empty without an explanation. |
| ON-3 | Demo mode | P0 | Loads 4 fixture jobs, a sample profile/CV, matches, one tailored document, one application, one interview. Clearly labelled "demo" and removable. |
| ON-4 | Health/doctor | P0 | `scout doctor` reports Python, DB schema, write access, web build, worker lease, source health, AI provider. |

### 2.2 Identity and preferences

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| PR-1 | Identity: name, headline, email, phone, location, country, timezone, links, summary | P0 | Validated email/URL; visible in exports; PII never logged. |
| PR-2 | Target roles, seniority, locations/cities, remote modes, employment types | P0 | Stored as structured values; matching consumes them immediately. |
| PR-3 | Salary minimum, currency, period; language levels; industries to avoid; company sizes | P0 | Matching checks salary/language/industry; blocked reasons are explicit. |
| PR-4 | Constraints: work authorization by country, visa needs, relocation, commute, notice period, availability | P0 | Authorization/relocation are hard gates with "unknown" handling; no fabricated eligibility. |
| PR-5 | Multiple CV bases and variants | P1 | A base can be selected per job; generated docs record the base version. |
| PR-6 | Profile completeness and evidence coverage indicators | P1 | Shows missing fields and unverified achievements; links to edit. |

### 2.3 CV import and career graph

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| CV-1 | Upload PDF, DOCX, TXT, Markdown | P0 | Size/type limits; text extraction for PDF/DOCX; original file retained with SHA-256. |
| CV-2 | Parse into structured sections: experience, achievements, skills, education, projects, languages, certifications | P0 | Parser returns proposals with source spans; user reviews/accepts; no silent overwrite. |
| CV-3 | Preserve original text | P0 | `source_quote` stored for each extracted fact; source document linked. |
| CV-4 | Manual CRUD for all fact kinds | P0 | Create/edit/archive; validation; audit entries. |
| CV-5 | Achievement evidence: metric, scope, source, verification | P0 | Fields stored; unverified facts visibly marked; tailoring prefers verified facts. |
| CV-6 | Merge/deduplicate facts | P1 | User can merge duplicates; links and document claims are repointed; audit records before/after. |
| CV-7 | Base CV rendering | P0 | Deterministic render from facts + profile; markdown/HTML export; no ungrounded additions. |

## 3. Sources and discovery

### 3.1 Registry

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| SR-1 | Source registry with adapter type, country tags, pack, mode, compliance class, config, credentials reference, rate limit | P0 | Seeded registry; CRUD via API/UI; validation rejects unsafe combinations. |
| SR-2 | Country packs loaded from YAML resources | P0 | `global` and `il` packs load; pack metadata includes cities, languages, currencies, source slugs, notes. |
| SR-3 | Enable/disable source, run now, view health | P0 | Source health shows last run, success, failures, counts, error; scan can target one source. |
| SR-4 | Assisted sources | P0 | LinkedIn, Indeed, AllJobs, Drushim, JobMaster, JobNet, Janglo, Nefesh B'Nefesh produce search links and accept pasted URLs; no fetch of restricted pages. |
| SR-5 | Credentialed sources | P0 | Adzuna/Jooble/Careerjet require configured credentials; missing credential = actionable error, not silent empty result. |
| SR-6 | Custom source | P1 | User can add an RSS feed, ATS board, or assisted source from the UI; validated before save. |
| SR-7 | Target-company lists / VC portfolio boards | P2 | Designed as a source-list grouping; not required for first full release. |

### 3.2 Fetch, normalize, dedupe

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| SR-8 | Adapter contract: `fetch` returns raw records; normalizer maps to canonical job | P0 | Contract tests for each adapter; fixture-based tests never hit network. |
| SR-9 | Normalize title, company, location, country, remote, employment type, seniority, salary, language, visa signals, posted date, description, apply URL | P0 | Golden fixtures for IL/global, Hebrew/English, remote/hybrid. |
| SR-10 | Dedupe exact and near-duplicate jobs | P0 | Exact key and fuzzy fingerprint (title/company/location); merge sources, keep earliest/last-seen; no double application warning. |
| SR-11 | Freshness and closed-job handling | P0 | Jobs absent from a successful full scan are marked stale after N days; user can hide; stale jobs excluded from Today. |
| SR-12 | Manual URL import + global paste | P0 | A Paste job link action on Today and Sources; SSRF-safe fetch for allowed hosts; JSON-LD JobPosting extraction when present; restricted hosts store URL + user-pasted description with no fetch; robots respected. |
| SR-13 | Source isolation and failure handling | P0 | One adapter failure never aborts the scan; recorded per source; retry with backoff; rate limits honored. |
| SR-14 | Source run history | P0 | Each run stores trigger, duration, counts, errors, catch-up flag. |
| SR-15 | Email alerts/newsletters ingestion | P1 | Optional IMAP folder/label scan; parse obvious job alerts; dedupe; never mark read/delete; disabled by default. |

## 4. Matching

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| MA-1 | Explainable fit score 0-100 with verdict | P0 | Components, weights, awarded points, ready score, and potential score stored; determinism test with fixed inputs. |
| MA-2 | Must-have vs nice-to-have | P0 | Requirement sentences classified; missing must-have caps the ready score and adds a gap; potential shown separately; false must-have can be corrected per job. |
| MA-3 | Two-sided evidence | P0 | Each support evidence has posting quote + fact ID + fact quote; each gap has posting quote and reason. |
| MA-4 | Constraint checks: location/remote, salary, language, authorization, industry, seniority | P0 | Hard blockers produce `blocked`; unknown values produce risk, not false blockers. |
| MA-5 | Negative signals/deal-breakers | P0 | Unpaid, commission-only, relocation-required (when prohibited), on-call extremes, avoid-industry; configurable. |
| MA-6 | "Why this job" narrative | P0 | Deterministic summary from top support/gap/risk evidence; no model required; never claims unsupported fit. |
| MA-7 | User feedback loop | P1 | Thumbs up/down with reason; weights adjust within bounds; feedback stored and shown. |
| MA-8 | Re-match on profile/preference change | P1 | Jobs marked stale for matching and re-scored lazily/by worker; Today reflects current profile. |
| MA-9 | Explain score changes | P1 | Version stored; when re-scored, a diff of components is available. |
| MA-10 | ATS/keyword sub-score | P2 | Optional, labelled as an internal heuristic, never presented as employer ATS truth. |

## 5. Tailoring

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TA-1 | Tailored CV from facts + job | P0 | Selects relevant facts; keeps chronology; no invented employer/title/date/metric. |
| TA-2 | Cover letter | P0 | Short, role-specific, evidence-linked; tone/length controls. |
| TA-3 | Application answers | P1 | Draft answers for common questions from facts; user edits; approval required. |
| TA-4 | Diff against base | P0 | Line diff with added/removed/unchanged; summary of changes; no hidden edits. |
| TA-5 | Claim ledger | P0 | Every claim stores text, section, fact IDs, source quotes, validation state. |
| TA-6 | Claim validation | P0 | Reject unknown fact IDs, empty facts, or unsupported entities/numbers/dates; Hebrew-aware; confirmation persisted for needs-review claims; validator tests. |
| TA-7 | Optional LLM editing | P1 | Provider/model recorded; prompt version; output must pass validator; fallback to deterministic on failure. |
| TA-8 | Versioning | P0 | Every generation/edit creates a version; approved/exported versions immutable; can compare/restore. |
| TA-9 | Export | P0 | Markdown, HTML (print-ready), JSON (claims metadata); PDF via browser print; files stored under exports. |
| TA-10 | Tone and length controls | P1 | Concise/standard/detailed; max bullets; one/two pages; cover letter word range. |
| TA-11 | No-fabrication lint | P0 | Numeric claims (years, team size, revenue, %), employers, titles, dates must trace to facts. |

## 6. Approvals and outbound actions

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| AP-1 | Approval inbox | P0 | List pending/decided/executed; preview, risk notes, payload hash (in details), requester, expiry. |
| AP-2 | Approval kinds: submit application, send email, export document, share document | P0 | Each kind has a schema and an executor; unsupported kinds rejected. |
| AP-3 | Explicit decision | P0 | Server-derived human actor; agent/service actors refused; decision audited; content hash bound. |
| AP-4 | Payload integrity | P0 | Approval hash and document content hashes rechecked at execution; changed content invalidates approval. |
| AP-5 | No silent sending | P0 | Executors only run from an approved approval; tests cover each path; export can be one "Approve & export" action that still records the full approval. |
| AP-6 | Execution modes | P0 | `open_url` (human submits), `export_file`, `mailto`, `smtp` (optional, approved), `copy`; result recorded. |
| AP-7 | Expiry and undo | P1 | Approvals expire; export can be revoked from the app (file remains on disk, marked revoked); audit. |
| AP-8 | Approval inbox in Today | P0 | Pending approvals and their risk notes appear on Today. |

## 7. Applications

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| AJ-1 | Create application from job | P0 | One application per job; state `discovered`/`shortlisted`/`tailoring` initial; documents attachable. |
| AJ-2 | State machine | P0 | `discovered → shortlisted → tailoring → approved → applied → screening → interview → offer → rejected/withdrawn`; illegal transitions rejected with 409. |
| AJ-3 | Event log | P0 | Every state change, document attachment, outbound action, note, contact change; actor/time/metadata. |
| AJ-4 | Documents sent | P0 | Exact document version IDs, export files, channel, timestamp, confirmation reference. |
| AJ-5 | Contacts and conversations | P1 | Contacts CRUD; notes; optional email messages associated. |
| AJ-6 | Deadline and next action | P0 | Due dates; Today surfaces; overdue styling; completion. |
| AJ-7 | Follow-ups | P0 | Schedule, due, done/dismissed; worker catches up; templates with approval for sending. |
| AJ-8 | Board and table views | P1 | Kanban by state; table with filters; counts. |
| AJ-9 | Withdraw/reject/offer reasons | P1 | Closed reason and notes; learning summary. |
| AJ-10 | Duplicate application warning | P0 | Same canonical job or same company+title within 30 days warns before creating. |

## 8. Interviews

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| IN-1 | Interview record | P0 | Stage, date/time, format, location/link, interviewers, notes, status. |
| IN-2 | Role-specific questions | P0 | Generated deterministically from requirements + gaps + seniority; categorized (technical, behavioral, role, company, gap). |
| IN-3 | STAR stories from real facts | P0 | Story sections link to fact IDs; no invented result; gaps flagged. |
| IN-4 | Company research notes with sources | P1 | Manual or assisted notes with URLs; model summaries cite stored sources; no unsourced claims. |
| IN-5 | Questions to ask | P0 | Generated from role/company/stage; user can edit. |
| IN-6 | Mock interview and feedback | P1 | Local text-based practice: question, answer, self-review checklist, optional model feedback grounded in answer; no score theatre. |
| IN-7 | Post-interview notes and thank-you | P0 | Capture notes; create follow-up draft; approval required to send. |
| IN-8 | Interview calendar export | P1 | ICS file with interview details. |

## 9. Today / daily brief

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TD-1 | Daily brief | P0 | Date, new high-fit jobs, pending approvals, due/overdue follow-ups, upcoming interviews, one recommended next action; source health in a quiet footer; session progress and done state. |
| TD-2 | Top matches | P0 | Top 3-5 with ready/potential score, company, location, salary, why/gap headline, effort estimate. |
| TD-3 | Capture + inbox zero | P0 | Global Paste job link; items can be actioned (shortlist/defer/hide/approve/done) inline; counts and session progress update. |
| TD-4 | Catch-up brief | P0 | After downtime, one current brief covering "since last check", not a pile of stale briefs. |
| TD-5 | Weekly review | P2 | Sources, outcomes, stale applications, time-to-response; designed but deferred. |

## 10. Documents

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| DC-1 | Library of uploaded and generated documents | P0 | Filters by kind/status/job; search; preview. |
| DC-2 | Claims and evidence panel | P0 | Per-document list of claims, fact links, validation status, model/provider. |
| DC-3 | Diff and version history | P0 | Compare versions; restore as new draft; approved versions immutable. |
| DC-4 | Export history | P0 | Files, hashes, timestamps, approval IDs. |
| DC-5 | Manual upload attachments | P1 | Extra portfolio/transcript files attach to applications. |
| DC-6 | Document deletion | P1 | Soft-delete with audit; referenced-by-application warning. |

## 11. Sources / settings / operations

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| OP-1 | Settings: server, storage, worker schedule, model provider, email, privacy | P0 | Validated, persisted, secrets masked; restart-only fields flagged. |
| OP-2 | Worker status and controls | P0 | Last/next run, current job, pause/resume, run-now; heartbeat; stale lease recovery. |
| OP-3 | Backup/restore | P1 | Consistent SQLite backup + files manifest; restore documented. |
| OP-4 | Audit log viewer | P1 | Filter by entity/action/time; export. |
| OP-5 | Data export | P0 | JSON, markdown, CSV for applications; files including PDFs/docs and generated documents. |
| OP-6 | Delete all data | P0 | Typed confirmation; removes DB, files, keys, config; audit to stderr only after deletion. |
| OP-7 | Model provider config | P0 | `rules` default; OpenAI-compatible base URL/model/key; test connection; no key in logs/export. |
| OP-8 | Email config | P1 | IMAP read-only; SMTP optional; passwords encrypted; connection test. |

## 12. Trust, evidence, audit

| ID | Requirement | Priority | Acceptance |
|---|---|---|---|
| TR-1 | Fact provenance | P0 | Every fact can show source document, quote, created/updated, verification. |
| TR-2 | Job line provenance | P0 | Quotes stored with section offsets; link to original URL. |
| TR-3 | Document provenance | P0 | Base version, generator, provider/model, prompt version, claims, timestamps. |
| TR-4 | Application audit | P0 | Append-only events + export; no silent edits. |
| TR-5 | Source record | P0 | Every job records source and external ID; merged duplicates retain all sources. |
| TR-6 | Export history | P0 | `scout export` includes approvals, applications, documents, facts, jobs, sources, audit. |
| TR-7 | No telemetry | P0 | Grep/security test: no analytics SDK, no outbound call without explicit config. |

## 13. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NF-1 | Install | `pip install -e .` / wheel + `npm ci && npm run build`; one command dev script. |
| NF-2 | Startup | API ready < 2 s on a typical laptop; web first paint < 1.5 s local. |
| NF-3 | Scan | 500 jobs normalized/matched in < 30 s without model calls; per-source timeout. |
| NF-4 | DB | SQLite WAL; migrations checksummed; busy timeout; safe concurrent reads. |
| NF-5 | Security | Localhost by default; token required for non-loopback; CSRF header on mutations; SSRF guard; upload limits. |
| NF-6 | Privacy | No PII in logs by default; secrets encrypted; no telemetry; explicit consent for outbound. |
| NF-7 | Accessibility | WCAG 2.2 AA intent for contrast, focus, labels, keyboard, motion. |
| NF-8 | Reliability | Worker idempotent, lease-protected, catch-up bounded; no lost follow-ups. |
| NF-9 | Portability | Windows, macOS, Linux; Python 3.12+; optional Postgres. |
| NF-10 | Observability | Structured logs, request IDs, health/readiness, source run history, audit. |
| NF-11 | Tests | Core logic, adapters, approvals, evidence, API, CLI, worker; coverage ≥ 80%. |
| NF-12 | Documentation | README install/run/sources/privacy; docs for architecture, sources, evidence, ops. |

## 14. Out of scope for the first full version

- Multi-user accounts, teams, SSO.
- Hosted sync or mobile native apps.
- Automatic submission inside LinkedIn/Indeed or any anti-bot bypass.
- Recruiter-side sourcing, candidate databases.
- Resume template marketplace/design editor beyond clean print layouts.
- Live covert interview assistance.
- Salary negotiation coaching (may be a later module).
- Automatic visa/legal eligibility determination.
- Scraping boards that prohibit it.
