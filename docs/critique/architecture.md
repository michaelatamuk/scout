# Architecture critique

**Reviewer role:** architecture
**Verdict:** strong spine, not implementable as written. Ten blockers are correctness/security holes or schema/doc mismatches; fix them before coding.

## Blockers

1. **Approval hash does not bind document content.** Hashing `{kind,payload}` with document IDs/versions lets a pending document change after the request. Add `content_sha256` and `diff_sha256`, freeze on approval request, and re-hash content at execute.
2. **`needs_review` confirmation is unpersisted.** Add per-claim confirmation (actor, at, note, request id) and an endpoint; approval-request rejects unconfirmed claims.
3. **Postgres "same migrations" is false** for forward FK references and naive `?` translation. Either remove Postgres from the first-version DoD or make it explicitly experimental with dialect DDL.
4. **Separate worker process contradicts the process-wide write lock.** For v1, the worker is in-process by default; `worker --once` is a single-process cron path. A DB-level lease prevents overlap. Do not claim cross-process locking.
5. **Lease can expire during a long scan.** Renew between sources/jobs and use a TTL longer than the maximum unit; a stale holder must not commit.
6. **Idempotency is promised but not stored.** Add `idempotency_keys`, deterministic export paths keyed by approval ID, and a crash-window test.
7. **Dedupe merge has no lifecycle.** Add `job_aliases`; deleting a source must not strand jobs with zero origins; canonical-key uniqueness needs alias handling.
8. **DDL/doc mismatches.** Add `job_sources.user_modified`, `job_runs.reason`, remove `email_messages.external_id` UNIQUE, add CHECKs for booleans/high-value enums, and stop defaulting claim validation to `grounded`.
9. **Hebrew claim validation is not implementable via capitalization.** Use language-aware entity checks (fact containment) and default Hebrew to `needs_review` where uncertain.
10. **"Worker never sends email" contradicts the executor model.** Until at-most-once is proven, the worker requests, never sends/executes.

## Should-change

- Adapter contract: add `FetchResult(jobs, partial, etag, errors)` or a generator; per-item error isolation; conditional requests.
- Only Greenhouse/Lever/Ashby/RSS/manual are real in v1; Workable/Comeet/Adzuna/Jooble/Careerjet are documented stubs/credential paths.
- Define assisted placeholder set (`{query}`, `{location}`, `{remote}`, `{language}`) and derive host allowlist from the template.
- API: `GET /api/jobs/{id}/origins` (plural), move CSV to `/api/exports/applications.csv`, derive actor server-side, add claim confirmation, match override, approval cancel, job archive.
- Fix the API match example (`score 49, verdict stretch, must_have_pass false`; show potential separately).
- Define years extraction, currency mismatch, commute, and requirement weights as functions/tables.
- Add normalization for employer variants and skill aliases in the validator; cap bullets/one page.
- Audit: add hash chaining or downgrade the tamper-evidence claim.
- Store the fact version/quote used in a claim; add `fact_updated_at`.
- Wire `openapi-typescript` drift check; reconcile rate-limit column vs 1 req/s host policy; link source runs to job runs.

## What changed in the plan

- Approval payload now includes content/diff hashes and frozen versions; claim confirmations are a table.
- Postgres is labelled experimental; SQLite is the supported default.
- Worker is in-process by default; `--once` is a cron path; lease is renewed per unit and stale holders are fenced.
- Idempotency and job alias tables added.
- DDL mismatches fixed; CHECKs added; claim default changed.
- API corrections and a plural origins endpoint.
- Hebrew validator rule added.
- Real adapter list narrowed; remaining adapters are explicit, fixture-tested best-effort paths.
- Audit claim softened unless hash chaining is added.

## Deferred

Hash-chained audit, fact-version snapshots, a dedicated job queue, and a fully tested Postgres CI lane. These are documented as follow-ups, not claimed as done.
