# 07 — System architecture

**Status:** planning baseline
**Style references:** engram (layered Python, raw SQLite, checksummed migrations, PWA built into the wheel) and openJiuwen Works (domain/application/adapters/interfaces, typed evidence, approval gates, React shell with custom hash routing).

## 1. Shape

Scout is a **modular monolith** with one Python package, one database, one file store, and three entry points. There is no microservice split, no message broker, and no required cloud dependency.

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                              Interfaces                                     │
│  FastAPI (web + JSON API)      CLI (argparse)        Worker (loop/once)      │
│  React PWA (static dist)       scout ...             scout worker           │
└───────────────┬───────────────────────┬───────────────────────┬─────────────┘
                │                       │                       │
┌───────────────▼───────────────────────▼───────────────────────▼─────────────┐
│                           Application layer                                  │
│  profile · sources · discovery · matching · tailoring · approvals ·          │
│  applications · followups · interviews · today · export · settings · audit   │
└───────────────┬───────────────────────────────────────────────┬─────────────┘
                │                                               │
┌───────────────▼──────────────────┐              ┌─────────────▼─────────────┐
│             Domain               │              │         Adapters         │
│  models · enums · state machines │              │ source adapters · HTTP   │
│  matching rules · claim validator│              │ robots · LLM · email     │
│  composer · diff · scoring       │              │ crypto · files · clock   │
└───────────────┬──────────────────┘              └─────────────┬─────────────┘
                │                                               │
┌───────────────▼───────────────────────────────────────────────▼─────────────┐
│                              Store                                           │
│  SqlDatabase (SQLite default / Postgres optional) · migrations ·            │
│  repositories · backup · ULID clock                                         │
└──────────────────────────────────────────────────────────────────────────────┘
```

Dependency rule:

```text
interfaces → application → domain
                     ↘ adapters (protocols defined in domain/application)
interfaces → store (via application composition only)
application → store
adapters → domain (protocols, value objects)
domain → nothing outside stdlib
store → nothing outside stdlib + driver
```

Enforced with `import-linter` contracts in CI, not just documentation.

## 2. Source tree

```text
src/scout/
  __init__.py
  __main__.py
  version.py
  config/
    __init__.py            # Settings value object, load(), env
    defaults.py            # defaults and setting registry
  domain/
    __init__.py
    enums.py
    errors.py
    models.py              # dataclasses for facts, jobs, matches, docs, approvals
    clock.py               # utc_now(), day keys
    ids.py                 # prefixed ULID
    text.py                # normalization, tokenization, quote extraction
    matching/
      extract.py           # requirements, salary, location, language, visa
      score.py             # deterministic scoring + evidence
      explain.py           # "why this job" narrative
    tailoring/
      composer.py          # deterministic CV/letter assembly
      claims.py            # claim ledger + validator
      diff.py              # unified diff + change summary
    applications.py        # application state machine
    approvals.py           # approval state machine, payload hash
    states.py              # transition tables
  store/
    __init__.py
    database.py            # Dialect, SqlDatabase, transaction, backup
    migrate.py             # checksummed migration runner
    migrations/
      0001_initial.sql
    repositories/
      profile.py facts.py jobs.py matches.py documents.py
      applications.py approvals.py interviews.py ops.py
  application/
    __init__.py
    profile.py             # import CV, CRUD facts, preferences
    sources.py             # registry, scan orchestration, health
    matching.py            # match/re-match, feedback
    tailoring.py           # generate, edit, validate, versions
    approvals.py           # request/decide/execute
    applications.py        # lifecycle, documents, contacts, followups
    interviews.py          # questions, STAR, research, mock notes
    today.py               # brief, counts, next action
    export.py              # full export, document export
    ops.py                 # settings, backup, doctor, audit
  adapters/
    __init__.py
    http.py                # httpx client, timeouts, retries, UA, size caps
    robots.py              # robots.txt fetch/cache/check
    sitemap.py?            # (future)
    sources/
      base.py              # SourceAdapter protocol, FetchContext, RawJob
      greenhouse.py lever.py ashby.py workable.py comeet.py
      rss.py adzuna.py jooble.py careerjet.py
      assisted.py manual.py fixtures.py
      registry.py          # adapter factory
      packs/global.yaml packs/il.yaml
    llm/
      base.py rules.py openai_compat.py
      validate.py          # shared grounding validator
    email/
      imap.py smtp.py
    files.py               # safe paths, hashing, exports
    secrets.py             # Fernet/local key
    redact.py
  worker/
    __init__.py
    runtime.py             # lease, loop, heartbeat
    scheduler.py           # due computation, catch-up/coalescing
    jobs.py                # scan, brief, followups, email, housekeeping
  interfaces/
    __init__.py
    api/
      app.py               # create_app()
      deps.py              # request context, db, repos
      errors.py            # exception handlers → error envelope
      security.py          # auth, CSRF, headers, rate limit, body caps
      schemas.py           # pydantic request/response models
      routes/
        health.py today.py profile.py jobs.py sources.py
        matches.py documents.py applications.py approvals.py
        interviews.py settings.py ops.py
      static.py            # SPA serving
    cli/
      __init__.py
      main.py              # main(argv) entry
      parser.py
      commands/
        init.py serve.py worker.py scan.py import_job.py tailor.py
        status.py export.py approvals.py doctor.py backup.py
  resources/
    packs/global.yaml il.yaml
    demo/
      profile.json cv.md jobs/*.json
  py.typed
```

The tree is intentionally shallower than Works: one product, one team, one release. Feature packages live under `application/` and `domain/` rather than top-level namespaces.

## 3. Processes

### 3.1 Web server

`scout serve` (or `python -m scout serve`) starts uvicorn with the FastAPI app. On startup:

1. load settings (`SCOUT_HOME`, config TOML, env);
2. ensure data dirs;
3. open the database, run pending migrations under a writer lock;
4. seed the source registry if empty;
5. compose repositories and application services into `app.state`;
6. optionally start the in-process worker thread if `worker.enabled` and `--no-worker` was not passed;
7. serve the API and static SPA.

Only one process should own the worker lease. Multiple web workers are refused or run with `--no-worker`; the default is one process.

### 3.2 CLI

`scout` is a thin argparse front end. It composes the same application services with a direct database connection. It does not import FastAPI. `scout serve` imports uvicorn lazily. CLI commands print concise human output or `--json`; errors map to stable exit codes.

### 3.3 Worker

The worker runs either as a daemon thread inside `serve` or as `scout worker` / `scout worker --once`.

- Acquires `worker_leases` with a holder id and a TTL longer than the maximum unit of work (default 10 minutes); renews between sources/jobs and on a short heartbeat in long runs. Every write checks the lease holder before commit so an expired holder cannot continue.
- On startup, reconciles `job_runs` stuck in `running` to `failed` with a reason.
- Computes due slots from settings and the last successful run:
  - scans: interval (default 6h), coalesced to one catch-up run after downtime;
  - brief: daily at local brief time; generates the current day's brief and records missed days;
  - follow-ups: hourly; every pending item with `due_at <= now` is eligible;
  - email: optional, interval (default 15m);
  - housekeeping: daily (stale jobs, old logs, lease cleanup, backup if configured).
- Every execution writes a `job_runs` row with `scheduled_for`, `catch_up`, duration, and result.
- A missed run is executed once with `catch_up=1`; repeated missed intervals are recorded as `skipped` with `reason=coalesced`, not silently lost.
- The worker never sends an email, decides an approval, or submits an application. It can create a draft/approval request. In v1 it does not execute outbound actions; only a human-initiated API/CLI execution after an approved decision can do that.

## 4. Request flow: tailor and approve

```text
POST /api/jobs/{id}/tailor
  → application.tailoring.generate(job, profile, base_cv, options)
      → domain.tailoring.composer (pure)
      → domain.tailoring.claims.validate (pure)
      → optional adapters.llm (only if provider != rules)
      → store.documents.create_document + claims (transaction)
      → audit
  ← 201 {document, claims, diff, warnings}

POST /api/documents/{id}/approval-request
  → application.approvals.request(kind=export_document, payload={file formats}, document)
      → hash canonical payload
      → store.approvals.insert(pending)
      → audit
  ← 201 approval

POST /api/approvals/{id}/decide {decision:"approve", actor:"web-user", note}
  → application.approvals.decide
      → enforce human actor, pending status, expiry
      → store update approved + audit
  ← 200 approval

POST /api/approvals/{id}/execute {confirm:true}
  → application.approvals.execute
      → reload document; recompute payload hash
      → executor: export files to data/exports, or open URL descriptor
      → mark executed; link application document; audit
  ← 200 {result, files}
```

Every step is a separate transaction except document+claims, which are atomic. The approval stores the document version; a later edit cannot change what was approved.

## 5. Storage

### 5.1 SQLite

- `sqlite3` with `row_factory`, `WAL`, `foreign_keys=ON`, `busy_timeout=5000`, `synchronous=NORMAL`.
- One connection per request/command (thread-local or connection factory); a process-wide write lock (RLock) for writes, mirroring engram, to avoid `database is locked` under the web+worker threads.
- `transaction()` uses `BEGIN IMMEDIATE` for multi-statement writes.
- Migrations: `0001_initial.sql` + future `NNNN_name.sql`; SHA-256 checksums recorded; a changed applied migration is refused. The initial schema is the baseline; no separate `schema.sql`.
- Backup uses `sqlite3.Connection.backup()` while holding the write lock.

### 5.2 Postgres

`SCOUT_DATABASE_URL=postgresql://...` selects the Postgres path if `psycopg` is installed (`pip install 'scout-career[postgres]'`). The schema is written without forward foreign-key references and uses portable text/JSON types; placeholders are translated with a named-parameter adapter (not a blind `?` replace). This path is **experimental** in v1: it is documented, covered by an optional integration test (`SCOUT_TEST_POSTGRES`), and not claimed as CI-tested parity. SQLite is the supported default. If the driver is missing, startup fails with an actionable message; it never silently falls back.

### 5.3 Files

```
<SCOUT_HOME>/
  scout.db
  config.toml
  key                  # Fernet key, 0600 where supported
  files/<sha256>/<safe-name>       # uploads
  exports/<yyyy>/<mm>/<doc-id>/... # generated files
  backups/
  logs/scout.log
```

All user-controlled filenames are sanitized; storage keys are hashes + generated names. Path traversal is rejected. Export paths are written atomically (temp + replace).

### 5.4 Secrets

- Secrets live in the `secrets` table encrypted with Fernet (AES-128-CBC + HMAC). The key is generated on init and stored in `key` with restrictive permissions.
- Environment variables override stored secrets (`SCOUT_ADZUNA_APP_KEY`, `SCOUT_LLM_API_KEY`, etc.) and are never written to the DB or logs.
- The API returns only the secret name, a hint (last 2 characters if the user opts in), and updated_at.

## 6. Configuration

`Settings` is a frozen dataclass. Resolution order: defaults < `config.toml` < environment (`SCOUT_*`) < CLI flags. Unknown keys are rejected with a clear error. `SCOUT_HOME` defaults to `~/.scout`; `--home` overrides for the CLI, `SCOUT_HOME` for the server. The config file is written atomically; secrets are not written there.

```toml
[server]
host = "127.0.0.1"
port = 8765
open_browser = true

[worker]
enabled = true
scan_interval_hours = 6
brief_time = "07:30"
followup_interval_minutes = 60
email_interval_minutes = 15
timezone = "Asia/Jerusalem"

[ai]
provider = "rules"          # rules | openai-compatible
base_url = ""
model = ""
max_output_tokens = 1200
temperature = 0.2

[email]
enabled = false
imap_host = ""
imap_port = 993
imap_user = ""
imap_folder = "INBOX"
smtp_enabled = false
smtp_host = ""
smtp_port = 587
smtp_user = ""

[sources]
user_agent = "Scout/0.1 (personal job search; +https://github.com/michaelatamuk/scout)"
max_jobs_per_source = 500
request_timeout_seconds = 20
stale_after_days = 21
```

## 7. API and errors

- All routes under `/api`; OpenAPI at `/api/openapi.json`.
- Response envelope: success returns the resource directly; errors return `{"error":{"code":"...","message":"...","details":{...}}}`.
- Stable error codes map from domain exceptions (see 08).
- Validation errors are 422 with field paths; not-found 404; illegal state 409; approval required 428; approval invalid 409; auth 401; CSRF 403; rate limit 429.
- `X-Request-ID` accepted/generated and echoed; logs include it.
- Pagination: `?limit=&cursor=` for jobs/applications/audit; default 50, max 200. Cursor is an opaque base64 of `(sort_key,id)`.

## 8. Frontend architecture

- React 19 + TypeScript + Vite 7, `@tanstack/react-query` for server state, custom hash router, plain CSS tokens.
- `web/src/api/client.ts` wraps fetch, adds `X-Scout-Client: web` and CSRF token, parses the error envelope, and exposes typed helpers.
- Query keys: `["today"]`, `["jobs", filters]`, `["job", id]`, `["match", jobId]`, `["applications"]`, `["application", id]`, `["documents"]`, `["document", id]`, `["interviews"]`, `["sources"]`, `["settings"]`, `["health"]`.
- Mutations invalidate the affected keys and `["today"]`; optimistic updates only for list state changes (save/hide) with rollback.
- Build output goes to `src/scout/interfaces/api/static/dist` and ships in the wheel.
- PWA: manifest + service worker shell cache; API is network-only; an offline banner explains the local server requirement.
- No component library; a small primitives module + feature components keeps the bundle small and the visual language distinct.
- Markdown rendering uses `marked` + `DOMPurify`; external links get `rel="noreferrer noopener"` and a visible host.

## 9. Security architecture

- Bind `127.0.0.1` by default. Non-loopback binding requires `SCOUT_API_TOKEN` (≥32 chars) and enables bearer auth; the CLI prompts if missing.
- Mutating requests require `X-Scout-Client: web` or a bearer token; `Origin`, when present, must match the server origin.
- Security headers: CSP (`default-src 'self'`; no inline scripts except the built bundle; `connect-src 'self'`), `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options: DENY`, `Permissions-Policy`.
- Body caps: 2 MB JSON, 25 MB multipart; upload MIME/extension allowlist; PDF/DOCX/TXT/MD only.
- SSRF guard for manual URLs: http/https, resolved IP must be public, no redirects to private ranges, max 5 MB, timeout, content-type check. DNS rebinding mitigated by resolving once and connecting to the resolved IP where practical; otherwise reject private results and document the residual risk.
- Robots: central `RobotsCache` per host; `can_fetch` checked before every non-assisted fetch; `Crawl-delay` honored; default 1 req/s per host, configurable lower.
- Rate limiting: in-memory token bucket per client IP for mutating endpoints and LLM calls; 429 with `Retry-After`.
- No telemetry. No third-party scripts. No remote fonts.
- Audit log is append-only from the application's perspective; no API to edit/delete audit entries (delete-all wipes the DB).

## 10. Observability

- `logging` with a compact key=value or JSON formatter to stderr and a rotating file; levels via `SCOUT_LOG_LEVEL`.
- Request middleware logs method, path, status, duration, request id; never query strings containing tokens, bodies, emails, or CV text.
- `model_calls` records provider/model/purpose/prompt hash/tokens/latency/status; never prompt or completion text.
- `/api/health` (liveness), `/api/ready` (DB + schema + static build), `/api/ops/status` (worker, sources, counts).
- Source runs and audit are user-visible observability.
- No OpenTelemetry dependency in v1; the design leaves a hook in `logging`/middleware for a future adapter.

## 11. Concurrency and consistency

- SQLite writes are serialized in-process. The default deployment runs the web server and worker in **one process**; `scout worker --once` is a single-process cron path that must not run concurrently with a long web scan. The DB lease prevents overlapping worker runs; it is not a cross-process write lock. Do not claim otherwise.
- Scans run in a worker thread; the API can trigger a scan but never blocks a request on a full source fetch. A scan job row is created and the UI polls status. `worker --once` renews the lease between sources.
- Tailoring is synchronous for the deterministic path (<200 ms typical) and may be synchronous for a model call with a 60 s timeout; the API returns a clear timeout error and keeps the draft if the model fails.
- Approval execution is synchronous for file export; `open_url` returns a descriptor, and the user's browser does the navigation.
- All writes use optimistic concurrency where relevant (`updated_at` precondition optional; application state transition is atomic SQL `UPDATE ... WHERE state IN (...)`).

## 12. Failure modes and degradation

| Failure | Behaviour |
|---|---|
| Source 429/5xx | Retry with backoff (max 2), mark run partial, health degraded, keep previous jobs. |
| Source parse error | Record error, zero inserts for that source, other sources continue. |
| Robots disallow | Skip with `blocked` health and a clear note; never bypass. |
| Model timeout/error | Keep deterministic draft; banner; model call marked failed; no retry loop. |
| Claim validation failure | Reject the generated version, keep previous draft; user sees failed claims. |
| DB locked | Retry inside busy timeout; API returns 503 after threshold with "try again". |
| Worker crash | Lease expires; next worker reclaims; stuck runs reconciled to failed; catch-up computes missed work. |
| Disk full | Writes fail with a clear error; no partial export (temp + replace); health degraded. |
| Static build missing | API works; `/` returns a developer instruction page, not a blank screen. |
| Postgres unavailable | Startup fails with a clear message; no silent fallback to SQLite. |

## 13. Architecture decisions (ADRs)

| ADR | Decision | Why |
|---|---|---|
| 001 | Modular monolith, not services | One user, one machine, one transaction boundary. |
| 002 | Raw SQL + repositories, no ORM | Inspectable schema, portable SQL, matches reference style, easy export. |
| 003 | Deterministic rules first; LLM optional | Reproducible tests, offline default, no fabrication dependency. |
| 004 | Evidence graph in SQL, not prose | Queryable claims, approvals can revalidate, audit is real. |
| 005 | Approval as a first-class aggregate | Enforcement is testable; payload hash prevents bait-and-switch. |
| 006 | Assisted adapters for restricted boards | Compliance is a product constraint, not an afterthought. |
| 007 | React 19 + Vite + plain CSS | Reference stack, small dependency surface, distinct visual system. |
| 008 | SQLite default; Postgres experimental by connection string | Local-first; no false parity claim. |
| 009 | One worker lease, coalesced catch-up, one process by default | Correct after downtime without a queue service. |
| 010 | Country packs as YAML + registry rows | Adding a country is data, not a code fork. |
| 011 | No telemetry, no accounts | Trust and simplicity; multi-user is a separate product. |
| 012 | Build SPA into the wheel | One install, no Node at runtime. |

## 14. What we are deliberately not building

- A plugin system or general agent runtime.
- A queue service, Redis, Celery, or a separate worker binary.
- A graph database or vector store for matching. Matching is explainable token/requirement logic; vectors can be added later for dedupe/research, not for the core score.
- A browser automation subsystem. No Playwright/Selenium in the product path.
- A multi-tenant auth system.
- A hosted LLM proxy. The optional adapter calls a user-configured endpoint directly.
