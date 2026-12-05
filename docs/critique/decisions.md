# Critique decisions — what changed and why

**Date:** 2026-12-05
**Inputs:** product, architecture, security/privacy/legal, UX critiques (see sibling files).
**Scope rule:** the user explicitly asked for the full feature set, not an MVP. The plan keeps the mandated features (interviews, worker, sources, approvals, web/CLI/worker, Israel pack) and reduces ceremony/implementation risk rather than deleting required capabilities. P2 polish is deferred explicitly.

## Decisions

| # | Critique | Decision | Where |
|---|---|---|---|
| D1 | Assisted/manual import could fetch LinkedIn/Indeed | Added `allow_manual_fetch`; restricted hosts store URL + pasted text only, never fetch. Manual import checks it. | 09, 12 |
| D2 | Approval hash didn't bind content | Approval payload includes per-document `content_sha256` and `diff_sha256`; documents freeze on approval request; execute re-hashes. | 06, 07, 08, 10, 11 |
| D3 | `needs_review` confirmation was unpersisted | Added `document_claim_confirmations`; endpoint + approval gate. | 06, 08, 11 |
| D4 | Postgres same-migration claim was false | SQLite is the supported default; Postgres is **experimental**, same portable schema, no forward FKs, optional tests. Do not claim tested parity. | 06, 07, 14, 15 |
| D5 | Separate worker + process lock contradiction | v1 worker is in-process by default; `worker --once` is a single-process cron path protected by a DB lease. Docs no longer claim cross-process write locking. | 07, 14 |
| D6 | Lease could expire during long scans | Lease is renewed between sources/jobs; TTL > max unit; stale holder checks before commit; `worker --once` renews per unit. | 07, 14, 15 |
| D7 | Idempotency promised but not stored | Added `idempotency_keys`; deterministic export paths keyed by approval ID; crash-window test. | 06, 08, 13 |
| D8 | Dedupe merge had no lifecycle | Added `job_aliases`; source deletion preserves jobs and marks origins/stale; canonical lookup follows aliases. | 06, 09 |
| D9 | DDL/doc mismatches | Added `job_sources.user_modified`, `job_runs.reason`; removed `email_messages.external_id` UNIQUE; CHECKs on key enums/booleans; claim default no longer `grounded`. | 06 |
| D10 | Hebrew claim validation impossible via capitalization | Validator is language-aware; Hebrew uses fact containment + numbers/dates, uncertain cases → `needs_review`. | 10, 11 |
| D11 | Worker "never sends" contradiction | Worker requests/creates approvals; it does not decide or execute outbound actions in v1. | 07, 11 |
| D12 | Human actor spoofable | API derives actor from the server principal (`web-user`/`cli-user`), ignores body actor; step-up required for delete-all/high-risk; Host validation. Residual risk documented. | 08, 12 |
| D13 | `open_url`/`mailto` injection | http/https only, private IP block, no auto-open, punycode display; mailto built from structured fields, no cc/bcc/CRLF; "opened" ≠ "submitted". | 08, 11, 12 |
| D14 | Erasure incomplete | `secure_delete`, WAL checkpoint + VACUUM on delete-all, explicit backup deletion, key-free backups by default, redacted export option. | 12, 14 |
| D15 | "No fabrication" overclaim | Language changed to "grounded-by-construction, validator + human review"; no absolute guarantee. | 00, 01, 11, README |
| D16 | IMAP mailbox over-collection | Snippet + link default, allowlisted senders, `BODY.PEEK`, short TTL; added to data map. | 06, 12 |
| D17 | Audit tamper claims | Audit is append-only by convention, not tamper-evident; hash chaining is a follow-up. | 11, 12 |
| D18 | SSRF matrix incomplete | Added IPv4-mapped IPv6, decimal/octal, userinfo, 100.64/10, connection pinning; applies to model base URL. | 12, 13 |
| D19 | Empty first Today / IL assisted reality | Demo-first onboarding; global "Paste job link"; label sources as "opens search" vs "fetches jobs"; Today capture-first; source health demoted. | 00, 02, 04, 05, 09 |
| D20 | Score contradiction | Canonical rule: must-have gap caps "ready" at 49; UI shows "potential" and "ready"; API example fixed; false must-have can be corrected. | 05, 08, 10 |
| D21 | Approval ceremony | Exports: one deliberate "Approve & export" action that creates + decides + executes an approval; email/submission keep a second gate. Hash in details. | 05, 08, 11 |
| D22 | Evidence overload | Default top 3 support + 2 gaps; collapse rest; plain-language validation causes. | 05, 11 |
| D23 | Hebrew/RTL and contrast | Hebrew-capable system font stack; `dir="auto"`; RTL-correct posting/diff/export P0; split accent vs text tokens; contrast tests. | 05 |
| D24 | Onboarding optimism / CV friction | Confidence bands ("check this"), accept confident 80%, paste-text/manual fallback, multiple CV bases. | 04, 05 |
| D25 | Metrics unmeasurable/tautological | Split eval invariants from product outcomes; product metrics via opt-in local export/interviews, not telemetry. | 01 |
| D26 | Missing risks | Added cold start, CV import friction, retention, prose quality, adapter maintenance, local data loss to the risk register. | 15 |
| D27 | Adapter scope overclaim | Real v1 adapters: Greenhouse, Lever, Ashby, RSS, manual/assisted. Workable/Comeet/Adzuna/Jooble/Careerjet are fixture-tested credential paths/stubs; documented. | 09, 15 |
| D28 | API defects | `/origins` plural, CSV moved to `/api/exports/applications.csv`, actor derived, claim confirmation, match override, approval cancel, job archive. | 08 |
| D29 | Worker catch-up/DST | Injectable clock, ledger, coalescing tests, timezone-aware schedule; no auto-send. | 07, 13 |
| D30 | UI IA overload | Five primary destinations; Documents/Sources reachable contextually; still all required screens. | 05 |

## Things we deliberately did not do

- **Do not cut interviews, worker, sources, or approvals** despite scope concerns: they are in the user's definition of done.
- **Do not add a generic scraper or browser automation** to improve discovery: it violates the compliance posture.
- **Do not add telemetry** to measure product metrics: use opt-in local export and interviews.
- **Do not claim Postgres parity, tamper-evident audit, or absolute no-fabrication** without implementation/tests.
- **Do not add a queue service/Redis/Celery** for the worker: a lease and ledger are sufficient for one user.

## Build consequence

The implementation prioritises the trust spine and a working vertical slice: schema/migrations → profile/evidence → sources → matching → tailoring/approval → applications/follow-ups → interviews → web/CLI/worker → tests/docs. P2 polish (full RTL, weekly review, target-company packs, mock model feedback, encrypted vault, direct PDF) is explicitly after the first full version.
