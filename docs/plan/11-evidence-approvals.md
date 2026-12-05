# 11 — Evidence and approval model

**Status:** planning baseline
**Thesis:** evidence and approval are the product's trust layer. They are persisted aggregates with invariants, not UI copy. The guarantee is **grounded-by-construction plus validator plus human approval**; it reduces ungrounded claims but is not a mathematical proof. The README and UI say so plainly.

## 1. Three chains

Scout maintains three independent, linkable chains:

1. **Fact chain** — where a claim about the candidate comes from: source document → extracted quote → fact → document claim.
2. **Job chain** — where a claim about the role comes from: source → raw record → normalized job → requirement quote → match evidence.
3. **Action chain** — what left the machine: approval request → human decision → execution → application event → document file hash.

A reviewer can start at any sentence in an approved CV and walk to the fact, the source document, the job requirement, the approval, and the application record. `scout export` serializes all three.

## 2. Fact model

A **fact** is a small, user-owned statement. It is not a generated paragraph. Kinds: experience, achievement, skill, education, project, language, certification, other.

Fields that matter for trust:

- `source_document_id` — uploaded CV/LinkedIn export, if any.
- `source_quote` — the exact text that supports the fact; validated as a substring of the source document at import time.
- `metric`, `scope`, `evidence` — the user's structured support (e.g., "40M events/day", "platform-wide", "production dashboard reviewed by VP Eng").
- `verified` — user confirms the fact is accurate; unverified facts can still be used but are visibly marked and ranked lower.
- `created_at`, `updated_at`, audit events.

Rules:

- A generated document may only state what a fact states (or a direct composition of facts).
- A fact can be edited; existing approved documents keep the historical fact snapshot via claim quotes, and the claim records the fact version/quote used. If a fact changes materially, previously approved documents are not rewritten; the UI warns "this document was approved with an earlier version of fact F-12".
- Deleting a fact referenced by an approved claim is blocked (or requires archiving with a warning). The audit retains the claim and the quote.
- Facts are candidate-side data. No recruiter data, no third-party profiles.

### 2.1 Source quote validation

On import:

1. Normalize whitespace only (do not change characters).
2. Verify `source_quote` is a substring of the document text (case-sensitive after whitespace normalization).
3. Store `source_offset` when found.
4. If not found, mark the proposal `needs_review`; do not create a fact until the user confirms or edits the quote.

This prevents a parser or model from inventing a source.

## 3. Job line model

A **job requirement** stores:

- `kind`: must_have, nice_to_have, responsibility, signal.
- `text`: normalized requirement.
- `quote`: exact line from the posting.
- `section`: requirements/responsibilities/etc.
- `offset`: character position in the normalized text.
- `skill`: canonical skill key when known.
- `weight`: numeric influence.

The original job description and URL are retained. The quote is what the UI shows; the normalized text is what the matcher uses. If a source updates a job description, the job is updated and the match is re-versioned; old matches keep their quotes for audit.

## 4. Match evidence

Each evidence row is one of:

| Polarity | Meaning | Required fields |
|---|---|---|
| `support` | A posting requirement is backed by a fact | job_quote, fact_id, fact_quote |
| `gap` | A must/nice requirement has no supporting fact | job_quote, explanation |
| `risk` | A signal that may be a problem (salary below floor, on-call, unknown visa) | job_quote or job field, explanation |
| `neutral` | Context (responsibility, company info) | job_quote |

The score is derived from component calculations, not by summing evidence weights directly. Evidence explains the score; it does not replace the arithmetic. This separation keeps the UI honest and the tests stable.

### 4.1 What "every match reason links to a line" means

- Every displayed support reason has a job quote and a fact quote.
- Every displayed gap has a job quote and a reason ("no profile fact mentions X").
- Every risk has either a job quote or a named job field (salary, location, visa).
- The summary sentence is composed from those rows; it does not introduce a new reason.
- If the UI shows a component score, it links to the rows that contributed (or states "neutral/unknown").

## 5. Document claim model

A **claim** is a narrative line in a generated document. It stores:

- `section` (e.g., `summary`, `experience.acme.1`, `cover.paragraph2`).
- `text` (exact line/sentence).
- `fact_ids` and per-fact quotes.
- `validation`: grounded / needs_review / rejected.
- `source_quotes` for display.

A claim is not created for static identity fields (name, contact, links) or section headings. Education/experience titles and dates are claims too: they must link to the corresponding facts.

### 5.1 Validation checks (normative)

1. **Fact existence and ownership** — every ID exists, belongs to the profile, is not archived.
2. **Coverage** — ≥1 fact; skills lines link to skill facts; summary links to the facts it summarizes.
3. **Numeric grounding** — every number in the claim (including percentages, money, years, team size, volume, dates) appears in a linked fact's text/metric/scope/quote after normalization. Dates are compared to structured dates.
4. **Entity grounding** — organizations, titles, products, locations, certifications in the claim appear in a linked fact (or profile identity for contact/name).
5. **No new proper nouns** — unknown capitalized tokens (outside sentence starts, known tech names in the fact, company names from the job) are rejected.
6. **No agency/negation flip** — a model rewrite that changes "contributed to" into "led", or "not responsible for" into "owned", is rejected. Implemented with a small set of verb/negation checks plus a conservative rule: if the fact and claim differ in first-person agency verbs, require human review.
7. **No fabricated result** — if a STAR result or achievement result is absent, the text says "result not recorded" or omits the result; it never invents one.
8. **Length/tone** — enforced by the composer; model output outside bounds is rejected.

A failed check yields `rejected`; a wording change that cannot be mechanically proven but does not add facts yields `needs_review`. Approval requires zero `rejected` claims and explicit confirmation for each `needs_review` claim, persisted in `document_claim_confirmations` with actor, time, note, and request id.

### 5.2 Claim display

In the document preview, narrative lines have a small evidence marker. Clicking opens a rail:

```text
Claim
"Built an event-driven ingestion pipeline handling 40M events/day"

Evidence
F-12 · Achievement · Acme (2023–2025)
"Designed and built an event-driven ingestion pipeline handling 40M events/day."
Source: cv-2026.pdf, p.2 · verified
Linked job requirement: "Experience with high-volume event pipelines"
Validation: grounded ✓
```

If a claim is `needs_review`, the rail shows why and a checkbox "I confirm this wording is accurate"; confirmation is stored in `document_claim_confirmations` with actor/time/note. If `rejected`, the approve button is disabled with a fix link.

## 6. Provenance metadata

Every generated document stores:

- `base_cv_id` and base content hash;
- generator (`rules-v1` or provider/model/prompt version);
- job ID and match version;
- claims and their facts;
- `content_sha256` and `diff_sha256`;
- created/approved/exported timestamps;
- approval ID for the export;
- file hashes in `application_documents`.

`model_calls` stores provider, model, purpose, prompt hash, token counts, latency, status. It never stores prompt/completion text. This lets the user answer "which model touched this document, when, and how much did it cost" without leaking content.

## 7. Approval model

### 7.1 What requires approval

| Action | Approval kind | Executor |
|---|---|---|
| Export tailored CV/letter to files | `export_document` | File writer |
| Submit an application | `submit_application` | `open_url` descriptor; human submits |
| Send an email/follow-up/thank-you | `send_email` | SMTP if configured, else `mailto`/copy |
| Share a redacted bundle | `share_document` | Local bundle writer |

Reading sources, scanning, matching, generating a draft, saving notes, and moving an application to `shortlisted`/`tailoring` do not require approval. They do not leave the machine (except source fetches, which are read-only and configured).

### 7.2 Approval record

```json
{
  "id": "apr_01J...",
  "kind": "export_document",
  "status": "pending",
  "title": "Export CV + cover letter for Acme",
  "summary": "Two files, current versions, no submission.",
  "payload": {
    "document_ids": ["doc_cv", "doc_cover"],
    "versions": [3, 2],
    "content_sha256": ["...", "..."],
    "diff_sha256": ["...", "..."],
    "formats": ["md", "html"],
    "job_id": "job_01",
    "application_id": "app_01"
  },
  "preview_md": "...",
  "risk_notes": [
    "The ATS asks for a salary expectation; none is included in the export.",
    "The posting does not state visa sponsorship."
  ],
  "payload_hash": "sha256:...",
  "requested_by": "web-user",
  "expires_at": "2026-12-12T09:00:00+00:00",
  "created_at": "2026-12-05T09:00:00+00:00"
}
```

Hash: `sha256(canonical_json({"kind": kind, "payload": payload}))`, lowercase hex. The payload includes each document's `content_sha256` (and diff hash), and the document is frozen when the approval is requested. The server computes the hash; client hashes are ignored. Execution recomputes the approval hash and each document content hash from disk/DB; a mismatch is a 409 and an audit event.

### 7.3 Decision rules

- The decision actor is derived server-side from the authenticated principal (`web-user` or `cli-user`); a body-supplied actor is ignored. Agent/service identities are refused with 403 and an audit event. In a localhost single-user install, "human" means the local account/process running the server; this residual risk is documented, and delete-all/outbound send require an explicit confirmation (and re-presenting the token when configured).
- `decision=approve` requires `status=pending` and `now < expires_at`.
- `decision=reject` requires `status=pending`; note optional but recommended.
- A decision is final for that approval. To change the outcome, request a new approval.
- The decision stores actor, time, note, request id, and (for web) a client fingerprint (IP is not stored; user agent hash optional).
- Agent/service identities are refused with 403 and an audit event. The worker can request and execute approved actions, but cannot approve.

### 7.4 Execution rules

- Execution requires `status=approved`, `confirm=true`, and a matching payload hash.
- Execution is idempotent per approval: a successful execution stores the result and returns it on retry; a second side effect is not performed.
- Execution failure marks `failed` with a sanitized error; the user can request a new approval.
- `export_document`: re-load the exact document versions; refuse if a version is no longer `approved`/`exported` or its claims are invalid; write files atomically; compute hashes; record paths; link `application_documents` if an application exists.
- `submit_application`: never auto-fills a third-party form. It validates the URL (http/https, public host/IP, punycode display) and returns `{mode:"open_url", url, instructions}`. The UI does not auto-open; the user clicks. Scout records "opened at", never "submitted"; the user marks applied with channel/confirmation. If the ATS has a public, documented application API and the user explicitly configures it, a future adapter could submit; not in v1.
- `send_email`: if SMTP is configured and the payload is approved, send; otherwise return a structured `mailto:`/copy payload built from allowlisted fields (single recipient, no cc/bcc/CRLF). The result records Message-ID if sent. No silent retry.
- `share_document`: produce a local redacted bundle; no network upload.

### 7.5 Expiry and revocation

- Default TTL 7 days, configurable 1–30. Expired approvals cannot execute; status becomes `expired` lazily on read/execute.
- Approving does not send. The user can still reject an approved-but-unexecuted request (status → `rejected`), audited.
- Exported files can be revoked in the UI (marked `revoked`); the file remains on disk, and the app warns that revocation does not unsend an email or unsubmit an application. Audit records the revocation.
- Deleting a document referenced by an executed approval is blocked; archive instead.

## 8. Audit log

Every mutation writes an audit row:

```json
{
  "actor": "web-user",
  "action": "approval.executed",
  "entity_type": "approval",
  "entity_id": "apr_01",
  "summary": "Exported 2 documents for Acme",
  "data": {"files": [{"path": "exports/...", "sha256": "..."}], "application_id": "app_01"},
  "request_id": "req_01"
}
```

Audited actions include: profile/preferences/constraints changes, fact CRUD/merge, CV import/accept, source CRUD/scan, job import/state/feedback, match recompute, document generate/edit/validate/approve/export, approval request/decide/execute/fail/expire, application create/transition/document/contact/follow-up, interview create/prepare/edit/mock, settings/secrets changes, export/backup/delete.

The API has no update/delete for audit rows. The audit table is append-only by application convention; it is **not cryptographically tamper-evident** in v1 (hash chaining is a follow-up). A local user with database access can rewrite it. Logs are not a substitute for audit: the app log is redacted and rotating; the audit table is the durable record. The export includes the full log.

## 9. Application traceability

An application is the join of job, documents, approvals, events, contacts, and follow-ups. The detail screen answers:

- Which job/source/URL?
- Which document versions were exported, when, with which approval, and what are their hashes?
- What channel was used (ATS, email, manual)?
- What was the confirmation reference?
- Who did we speak to, and when?
- What is the next action and deadline?
- What changed, by whom, and when?

`application_events` is append-only. A state transition writes the event in the same transaction as the state update. Attaching a document writes an event. Adding a contact/follow-up writes an event. Sending an email writes an event on execution.

## 10. Follow-up audit

A follow-up is scheduled with a due date and a kind. The worker:

1. selects pending items with `due_at <= now`;
2. surfaces them in Today;
3. optionally drafts an email (approval required);
4. never marks them done automatically;
5. records missed intervals and catch-up in `job_runs`.

Completion is a user action with timestamp and optional note. A dismissed item keeps the reason. The audit shows the schedule and every change.

## 11. Undo and reversibility

| Action | Undo |
|---|---|
| Hide/shortlist job | Change state back; audit. |
| Fact edit | Restore previous values from audit (P1). |
| Document edit | Revert to previous version (creates a new draft). |
| Approval decision | Reject an approved-but-unexecuted approval; executed actions cannot be undone. |
| Export | Revoke the app record; file deletion requires explicit file action; email/submission cannot be undone. |
| Application transition | Reverse only where legal (e.g., applied → withdrawn is not an undo; it is a new state). No silent rewrites. |
| Delete fact/document | Soft archive where referenced; restore from archive (P1). |
| Delete all data | No undo; a key-free backup is the only recourse. |

The UI is explicit: "Undo" is offered only where it is truthful. It never claims to unsend an email.

## 12. Privacy and evidence

- Facts and documents are personal data. They are stored locally, never sent to a model unless the user enables a provider and requests generation.
- Model calls send only the selected facts and job text needed for the task; the UI states this before the first call. Prompt/completion text is not stored.
- Logs are redacted: no email addresses, phone numbers, CV text, tokens, or full URLs with query strings.
- Export includes personal data by design; it is user-initiated and written to a local path.
- Delete-all removes the DB, files, keys, config, WAL/SHM, and logs; it runs `secure_delete`, a WAL checkpoint, and `VACUUM`. Backups are not deleted automatically; the UI lists them and requires explicit deletion. Backups are key-free by default (secrets must be re-entered).

## 13. Failure and abuse cases

| Case | Response |
|---|---|
| A model output adds a metric | Validation rejects the claim; deterministic draft retained; warning; model call marked `invalid_grounding`. |
| A user edits a claim to add an unsupported number | Inline warning; approval blocked until fixed/reverted/confirmed with a note (needs_review). |
| An approval payload is swapped | Hash mismatch → 409; audit; no execution. |
| An agent tries to approve | 403; audit; no state change. |
| A source returns malicious HTML/JS | Text-only parsing; no script execution; HTML export escapes; CSP. |
| A manual URL points to localhost/private IP | SSRF guard rejects; audit. |
| A document is edited after approval | New version required; the old approval cannot execute the new content. |
| The worker crashes after export but before recording | Export is written atomically and the approval state is updated in a transaction; on retry, idempotency detects the existing file/hash. If the crash is between file write and DB commit, the file is orphaned; housekeeping reports it rather than silently reusing it. |
| An email is sent twice | SMTP executor uses an idempotency key and records message-id; retries are manual, not automatic. |

## 14. Minimal evidence UI contract

Every evidence-bearing UI element exposes:

- `data-evidence-kind` (support/gap/risk);
- `aria-label` describing the evidence ("Posting quote and CV fact for Python");
- a link to the fact/document and the original job URL;
- validation state text, not just color.

This makes the UI testable (Playwright can assert evidence links) and accessible.

## 15. Acceptance tests (normative)

1. A generated CV with a fabricated "team of 12" fails validation and cannot be approved.
2. A claim with a valid fact but a new employer name is rejected.
3. An approval with a changed payload cannot execute.
4. An agent actor cannot approve; a human can.
5. An exported file's sha256 matches the application document record.
6. A follow-up due during worker downtime is surfaced after catch-up and remains pending until the user acts.
7. Every support evidence row has both a job quote and a fact quote.
8. Every approved document claim has ≥1 existing fact; export metadata includes the claim ledger.
9. Deleting a fact referenced by an approved claim is blocked or archived with a warning.
10. `scout export` round-trips the evidence chain and approvals into a readable bundle.
