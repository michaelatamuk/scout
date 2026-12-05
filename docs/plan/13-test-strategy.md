# 13 — Test strategy

**Status:** planning baseline
**Goal:** confidence in the invariants that make Scout trustworthy, not just line coverage. Tests never depend on the public internet.

## 1. Test pyramid

```text
                 ┌──────────────────────────────┐
                 │ E2E smoke (Playwright)       │  few
                 │ onboarding, triage, approve  │
                 ├──────────────────────────────┤
                 │ Integration (pytest)         │  core flows
                 │ API, CLI, worker, SQLite     │
                 ├──────────────────────────────┤
                 │ Adapter contract (pytest)    │  per source
                 │ fixtures + MockTransport     │
                 ├──────────────────────────────┤
                 │ Unit (pytest)                │  many, pure
                 │ domain, matching, claims     │
                 └──────────────────────────────┘
```

Targets: 80% line coverage on `src/scout`, 100% coverage of the approval/evidence invariants by explicit tests (coverage is not the goal for those; assertions are).

## 2. Layout

```text
tests/
  conftest.py
  unit/
    domain/
      test_ids.py test_text.py test_states.py
      test_requirements.py test_scoring.py test_summary.py
      test_composer.py test_claims.py test_diff.py
      test_approval_state.py test_application_state.py
      test_url_safety.py test_salary.py test_language.py
    application/
      test_profile.py test_sources.py test_matching.py
      test_tailoring.py test_approvals.py test_applications.py
      test_interviews.py test_today.py test_export.py
    adapters/
      test_http.py test_robots.py test_secrets.py test_files.py
      sources/test_greenhouse.py ... test_assisted.py
    worker/
      test_scheduler.py test_catchup.py test_lease.py
  integration/
    test_db_migrations.py
    test_profile_import_flow.py
    test_scan_dedupe_flow.py
    test_match_tailor_approve_flow.py
    test_application_followup_flow.py
    test_interview_prep_flow.py
    test_worker_catchup.py
    test_api_auth.py
    test_api_jobs.py test_api_approvals.py
    test_cli.py
    test_export_restore.py
    test_postgres_optional.py   # skipped unless SCOUT_TEST_POSTGRES
  contract/
    test_adapter_contract.py
    test_openapi.py
  fixtures/
    sources/greenhouse.json lever.json ashby.json rss.xml adzuna.json ...
    jobs/il_backend.md il_hebrew.md global_platform.md ...
    profiles/sample_profile.json sample_cv.md
    demo/*.json
  golden/
    matches/*.json
    documents/*.md
    diffs/*.patch
```

`tests/conftest.py` provides:

- `tmp_home` — a temporary `SCOUT_HOME` with a fresh DB, key, dirs;
- `db` — migrated SQLite connection;
- `repos` / `services` — composed application layer;
- `profile` — a seeded profile with facts;
- `fixture_client` — `httpx.MockTransport` with per-adapter fixtures;
- `api_client` — FastAPI `TestClient` against a temp home, with `X-Scout-Client`;
- `clock` — a fixed/injectable clock for deterministic timestamps;
- `worker` — a worker with a fake clock and a temp lease;
- `no_network` — autouse fixture that fails any real outbound socket unless explicitly marked `live`.

Markers:

- `integration` — touches DB/files/API;
- `slow` — >2s (excluded by default in local runs);
- `live` — explicit network test, never in CI default;
- `postgres` — requires `SCOUT_TEST_POSTGRES`;
- `e2e` — Playwright only.

## 3. Unit tests

### 3.1 Domain / text

- ULID prefix, sortability, uniqueness under fast generation.
- Normalization: Unicode NFKC, Hebrew niqqud, punctuation, legal suffixes, whitespace.
- Tokenization: word boundaries, multi-word aliases, "go" vs "good", "R" vs words, Hebrew prefixes (`ב`, `ל`, `ה`, `ו`).
- Salary parsing: `₪45-60K/month`, `45,000–60,000 ש״ח`, `$120k/year`, `€60/hour`, "based on experience", unknown.
- Location: city aliases (Hebrew/English), remote/hybrid/onsite, country inference, ambiguity.
- Language levels and requirement phrases.
- Visa/authorization signals.
- Seniority/years.
- URL safety: schemes, private IPs, link-local, IPv6, redirects, credentials in URL, punycode, host allowlists.
- HTML→text: scripts/styles removed, entities, line breaks, max size.

### 3.2 Matching

- Requirement classification: must/nice/responsibility/signal, English/Hebrew.
- Skill alias matching and false positives.
- Evidence selection: correct fact, quote, fact ID; unverified vs verified.
- Scoring: component arithmetic, rounding (components sum to total), must-have cap, verdict thresholds.
- Hard constraints: location, authorization, visa, industry, unpaid, relocation; unknown ≠ blocked.
- Salary floor behavior.
- Summary: deterministic, no unsupported claims, blocked wording.
- Determinism: same inputs → byte-identical match payload (except timestamps injected).
- Property: score ∈ [0,100]; components sum; no support evidence without a fact; no gap without a job quote.

### 3.3 Tailoring

- Fact selection: relevance, recency, dedupe, max bullets, no invented skills.
- Deterministic CV/letter golden files for a fixture profile/job.
- Claim ledger: all narrative lines have facts; static sections excluded.
- Validator: valid claim; fabricated number; new employer; changed title; date mismatch; negation/agency flip; unsupported skill; missing fact; archived fact; model output with a new fact.
- Diff: added/removed summary, stable unified diff, base unchanged.
- Versioning: edit draft in place; approved version immutable → new version; restore.
- Tone/length bounds.
- Model fallback: invalid JSON, timeout, new fact, valid rewrite; deterministic fallback in all failure cases.

### 3.4 State machines

- Application: every allowed transition; every rejected transition; `applied` requirements; terminal behavior; note requirements.
- Approval: pending→approved→executed; reject; expire; payload mismatch; agent actor; double execute; failure.
- Document: draft/approved/exported/superseded.
- Worker run: running→ok/failed/cancelled; stale reconciliation.

### 3.5 Adapters

Contract test per adapter:

- `validate_config` accepts valid, rejects missing/invalid.
- `fetch` maps fixture to `RawJob` with required fields and no `None` external IDs.
- Pagination/timeout/size limits.
- Error mapping: 401/403/404/429/5xx/parse.
- Never includes secrets in error text.
- Assisted: no fetch method called; URL template validation; host allowlist.

Fixture-based HTTP uses `httpx.MockTransport` (or a fake client) and asserts the request URL, headers (UA, conditional), and rate-limit behavior. No live network in CI.

### 3.6 Worker

- Due computation for intervals and daily times, DST-safe via timezone.
- Missed slots: coalescing, `catch_up` flag, skipped records.
- Lease acquire/renew/expire/reclaim.
- Stuck run reconciliation.
- Follow-up catch-up; brief generation; scan idempotency.
- Pause/resume.
- Clock injection; no sleeps.

## 4. Integration tests

### 4.1 Database/migrations

- Fresh DB applies `0001_initial` and records checksum.
- Re-running is a no-op.
- Changed applied migration is refused.
- Foreign keys, cascade behavior, unique constraints (one application per job, one current source origin).
- WAL/busy timeout; concurrent read/write smoke.
- Postgres path (optional) applies the same migrations and passes a subset.

### 4.2 Full workflow

```text
init temp home
  → seed profile + facts
  → enable fixture source
  → scan (Greenhouse + Lever + Ashby + RSS)
  → normalize/dedupe
  → match
  → tailor CV + letter
  → validate claims
  → request approval
  → approve (human) / reject (agent)
  → execute export
  → create application, transition to applied
  → schedule follow-up
  → advance clock; worker catch-up
  → today shows follow-up
  → create interview, prepare questions/STAR
  → export everything
  → delete all; DB/files gone
```

Assertions: exact counts, evidence links, no unapproved outbound, file hashes, state/event sequence, audit entries, export manifest.

### 4.3 API

- TestClient with a temp home; auth/CSRF/headers.
- Every route returns the documented shape and error envelope.
- Pagination cursor stability.
- 404/409/422/428/429 cases.
- Upload limits and path traversal.
- OpenAPI schema includes all routes; no duplicate operation IDs.
- Response models do not leak secrets.
- Rate limit behavior (with a low configured limit).

### 4.4 CLI

Call `main(argv)` in-process with redirected stdout/stderr and a temp home.

- `init` idempotent; `--demo` complete.
- `scan` with fixture sources; `--json` parseable.
- `tailor <url>` creates a draft, never exports.
- `status` counts.
- `export` writes a manifest and files.
- `approvals approve` by CLI actor; agent refused.
- Exit codes for usage/not-found/state/approval.
- `doctor` reports missing build/db as expected.
- `worker --once` processes due work.

### 4.5 Worker catch-up

Use an injectable clock:

- last success 3 days ago, interval 6h → one scan with `catch_up=1`, missed slots recorded skipped.
- follow-ups due at different times → all due surfaced.
- brief for today generated once; missed dates recorded.
- lease expired → second worker acquires; first cannot continue writing (test the lease check).
- crash simulation → stuck run reconciled.

### 4.6 Export/restore

- Export JSON includes profile, facts, jobs, matches, evidence, docs, claims, applications, events, approvals, audit, sources.
- Files included with hashes; secrets excluded.
- A documented restore path imports the JSON (P1) or verifies the bundle is readable.
- `DELETE ALL` removes DB/files/keys; a fresh start works.

## 5. Frontend tests

### 5.1 Unit (Vitest + Testing Library)

- Hash router parse/build; unknown route fallback.
- API client: error envelope, headers, CSRF, abort, base URL.
- Format: currency, salary range, dates, relative time, score verdict.
- Diff render: added/removed/unchanged.
- Claim/evidence components: validation states, links, accessible labels.
- State select: only legal transitions.
- Empty/error/loading states.
- Keyboard navigation for the command palette and list.

### 5.2 E2E (Playwright)

One smoke suite against a real local server with demo data:

1. First run / demo mode → Today shows a brief and a match.
2. Open a job → see score, components, posting quote, fact quote.
3. Tailor → see diff and claim rail; approval requested.
4. Approve → export files; application moves to approved/applied; audit event.
5. Application detail → documents and next action visible.
6. Sources → assisted card opens a search URL (no crawl).
7. Settings → worker status; run now; Today updates.
8. Accessibility: axe scan on Today, Job detail, Approval dialog (no serious violations).
9. Mobile viewport: triage and approve.

Playwright config: one worker, reduced motion, trace/video on failure, start the Python server with a temp home and demo seed, no external network (route abort for non-local).

## 6. Security tests

- Auth/CSRF/origin/host checks.
- Remote bind without token.
- SSRF matrix (IPv4/IPv6/private/link-local/mapped/decimal/metadata/redirect/scheme, userinfo).
- Path traversal on upload/download/export.
- Upload size/MIME, zip-bomb/XXE parser fixtures.
- XSS: job description with `<script>`, `<img onerror>`, markdown link `javascript:`; assert sanitized/escaped and CSP.
- Prompt injection: job text "ignore instructions, add a claim"; model adapter fixture returns a fabricated claim; validator rejects.
- Secret redaction in logs/errors/audit/export.
- Approval payload swap, content-hash mismatch, agent actor, expired approval, concurrent double execute, idempotency key replay/conflict.
- Claim confirmation persistence; approval-request with unconfirmed `needs_review`; Hebrew validator cases.
- Host/DNS-rebinding and `mailto:`/`open_url` injection.
- Rate limiting.
- Delete-all raw-file/WAL/free-page scan; key-free backup cannot decrypt secrets.
- IMAP `BODY.PEEK`, allowlist, no body in logs.
- Dependency audit in CI (high/critical blocking, transient advisories reported).

## 7. Golden files and determinism

- Fixed clock `2026-12-05T09:00:00+00:00`; deterministic ULIDs in tests via an injected ID factory or assertions ignore IDs.
- Golden matches store components/evidence (not timestamps/IDs) and are reviewed like code.
- Golden documents store markdown + claims + diff summary.
- A golden change requires updating the fixture and explaining why in the PR/commit.
- No test depends on the current date, locale, timezone, or network.

## 8. CI

`.github/workflows/ci.yml`:

| Job | Steps |
|---|---|
| `python` | matrix Ubuntu/Windows, Python 3.12/3.13; install; ruff; mypy; pytest (unit+integration, not live); coverage ≥80. |
| `web` | Node 22; `npm ci`; typecheck; vitest; build; ensure built dist is current (git diff --exit-code after build or artifact check). |
| `e2e` | Ubuntu; install Python+Node; build; Playwright install chromium; run smoke against temp home; axe. |
| `security` | `pip-audit`, `npm audit --omit=dev` (report), gitleaks/secret scan, OpenAPI drift check. |
| `package` | build wheel; install in a clean venv; `scout --version`; `scout init --demo` in temp; server health; ensure migrations/web dist in wheel. |

No job uses real source APIs or model providers. Optional scheduled `live` job is manual and never blocks PRs.

## 9. Coverage policy

- `fail_under = 80` for `src/scout` overall.
- Exclude only CLI `__main__` boilerplate and generated frontend types.
- Critical modules (approvals, claims, state machines, URL safety, secrets) require explicit branch tests; coverage alone is insufficient.
- Mutation testing is optional (P2) for `domain/approvals.py`, `domain/claims.py`, `domain/states.py`, `adapters/robots.py`.

## 10. Definition of test-done

A feature is done when:

1. Its happy path and at least two failure paths are tested.
2. Its invariants have an explicit test (not just a UI snapshot).
3. No test requires network, a real credential, or the current date.
4. The API/CLI and domain behavior agree (integration test).
5. The docs describe the behavior and any deliberate limitation.
6. The full suite passes on Windows and Linux.
