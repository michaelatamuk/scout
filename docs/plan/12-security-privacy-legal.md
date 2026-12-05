# 12 — Security, privacy and legal constraints

**Status:** planning baseline
**Scope:** local single-user deployment, optional small home server, optional third-party APIs
**Not legal advice.** This document records engineering constraints and product policy. Laws and platform terms change; the user is responsible for their own use.

## 1. Assets

| Asset | Sensitivity | Where it lives |
|---|---|---|
| CV, work history, achievements, contact data | High (personal data) | SQLite + local files + exports |
| Application history, emails, interview notes | High | SQLite + local files |
| Source credentials (Adzuna/Jooble/Careerjet/SMTP/IMAP) | Secret | Encrypted `secrets` table or env |
| LLM API key | Secret | Encrypted store or env |
| Job postings and company notes | Low–medium (public data, but user interest is sensitive) | SQLite |
| Audit/evidence chain | High integrity | SQLite + exports |
| Encryption key | Secret | Local key file with restricted permissions |

The **interest graph** is sensitive even when the underlying data is public: which companies a person is considering, their salary expectations, visa status, and rejection history can reveal protected or private information. Treat the whole database as personal data.

## 2. Threat model

### 2.1 Adversaries

1. **Network attacker** on the LAN or a shared network, if the user binds to `0.0.0.0`.
2. **Malicious job posting / source** containing HTML/JS, prompt injection, huge payloads, or crafted links.
3. **Malicious local process** on a shared machine (out of scope beyond OS permissions/encryption at rest).
4. **Supply-chain attacker** in a dependency or the build.
5. **Platform/legal adversary** enforcing terms against scraping/automation.
6. **A user mistake**: approving the wrong document, exporting to a shared folder, sending to the wrong contact.
7. **Model provider** receiving personal data when enabled.
8. **A compromised browser extension** on the user's machine (cannot be fully mitigated by Scout).

### 2.2 Primary threats and controls

| Threat | Control |
|---|---|
| LAN exposure of career data | Localhost bind by default; non-loopback requires a strong bearer token; security headers; no CORS. |
| CSRF from a malicious website | Mutations require `X-Scout-Client: web` (custom header → preflight) or bearer; Origin check; SameSite cookies if cookies are used. |
| XSS via job description/CV text | React escapes by default; markdown rendered with DOMPurify; no `dangerouslySetInnerHTML` except sanitized HTML; CSP `script-src 'self'`. |
| SSRF via manual URL | Scheme allowlist, DNS resolution, private/reserved IP block, redirect re-validation, size/time limits, no metadata endpoints. |
| Path traversal via filenames | Generated storage keys; sanitize names; resolve and check prefix; never join user input directly. |
| Upload abuse | 25 MB cap, MIME/extension allowlist, parse in a subprocess/timeout where possible, no macro execution, store outside web root. |
| Secret leakage in logs/exports | Redaction; secrets never returned; exclude `secrets` from export; mask tokens; no request bodies logged. |
| Prompt injection in job text | Model prompts delimit job text as untrusted; the model can only rewrite selected facts; validator rejects new facts/entities; no tool use by the model. |
| Malicious source data | Text-only normalization; no HTML execution; size caps; strict JSON parsing; no dynamic imports. |
| Approval bait-and-switch | Payload hash + exact document versions + immutable approved versions. |
| Agent self-approval | Server-derived human principal; agent/service identities refused; worker cannot decide/execute. |
| Open URL/mailto injection | http/https only; public host/IP; no auto-open; structured mailto with single recipient, no cc/bcc/CRLF. |
| DNS rebinding | Host allowlist; Origin check; localhost default. |
| Brute force on remote token | Long random token, constant-time compare, rate limit, no token in URL/logs. |
| Dependency compromise | Locked frontend dependencies; pinned Python ranges; CI audit (`pip-audit`, `npm audit` best effort); no postinstall scripts where avoidable; Dependabot. |
| Database theft at rest | Optional OS full-disk encryption; secrets encrypted; document: state clearly that the DB/CVs are not encrypted by default. A future encrypted-vault option is designed, not claimed. |
| Backup leakage | Backups contain personal data; stored under the data dir with restrictive permissions; user can delete; export warns. |

## 3. Authentication and authorization

- **Default:** bind `127.0.0.1`; no login. Same-origin browser access only.
- **Remote:** `SCOUT_API_TOKEN` (≥32 chars) required. Bearer token or an HttpOnly, SameSite=Strict session cookie obtained by exchanging the token at `/api/session`. Tokens are compared with `hmac.compare_digest`.
- No user accounts, roles, or multi-tenancy. If the process is exposed, it is a single-user service; the token is the boundary.
- The CLI uses the local DB directly; it does not need the API. Remote CLI use can pass `--api-url` + token (P1).
- Approvals are decided by a server-derived principal (`web-user`/`cli-user`), not a client-supplied actor. There is no API key that can act as a human approver. High-risk actions (delete-all, outbound email) require explicit confirmation and, when a token is configured, re-presenting it. On a localhost single-user install, "human" means the local account/process running the server; this residual risk is documented, not hidden.
- File downloads require the same auth as the API; static SPA files are public but contain no data.

## 4. Session and CSRF

- If cookies are used: `HttpOnly`, `Secure` when HTTPS, `SameSite=Strict`, short TTL, rotate on login.
- Mutating requests must include `X-Scout-Client: web`; browsers cannot send custom headers cross-origin without a CORS preflight, and Scout does not enable CORS.
- `Origin` must match the request host when present; `Host` must be in an allowlist (`127.0.0.1`, `localhost`, the configured hostname) to reduce DNS rebinding; `Referer` is not trusted alone.
- JSON content type required for JSON mutations; no form-encoded state changes except uploads.
- Idempotency keys for high-risk retries.

## 5. Secrets

- Generated Fernet key in `<SCOUT_HOME>/key`; permissions `0600` on POSIX; Windows ACL best effort and documented.
- Secrets encrypted in `secrets` table: source API keys, SMTP/IMAP passwords, LLM key.
- Environment variables override stored secrets and are never persisted.
- The API returns only `{name, configured, hint, updated_at}`. No endpoint returns the value.
- Logs redact values matching token/key patterns and known secret names. Tests assert a secret never appears in logs, error messages, audit, or export.
- Secret rotation: update via settings; old value overwritten. No secret history.
- Export excludes the `secrets` table and the key file; the user must re-enter credentials on restore.

## 6. Privacy by design

### 6.1 Data minimisation

- Collect only what the workflow needs: identity/contact for documents, experience/skills for matching, preferences/constraints for filtering, applications for tracking.
- Do not collect date of birth, national ID, photo, marital status, health, or protected characteristics.
- Do not infer protected characteristics. Language and work authorization are user-provided constraints, not inferences.
- Job postings are public; do not store recruiter personal data beyond a contact the user chooses to add.

### 6.2 Local-first

- No telemetry, analytics, crash reporting, remote fonts, CDNs, or third-party scripts.
- Outbound network calls only:
  1. source fetches the user enabled/triggered;
  2. optional model calls the user configured and requested;
  3. optional email IMAP/SMTP the user configured.
- The health/status screens show what is configured and when the last outbound call happened.
- Tests assert no unexpected network calls in the default path.

### 6.3 Model data flow

- Default provider `rules`: no outbound model call.
- Before the first model call, the UI explains: which provider, base URL, what data is sent (selected facts + job text), and that prompt/completion text is not stored.
- The user can disable the model globally or per document.
- The adapter sends only the minimum: selected facts, job requirements, and instructions. It does not send the whole database, contacts, applications, or email. The base URL is validated against the SSRF guard; a non-HTTPS endpoint (except localhost) requires explicit confirmation.
- Provider retention/training policies are outside Scout's control; the UI links to the provider's policy and recommends a local model for sensitive data.

### 6.2a Email (optional)

- IMAP is disabled by default, read-only (`BODY.PEEK`), allowlisted senders/folder, and stores a snippet + link by default (full body only with explicit opt-in), with a TTL. It is not a shadow mailbox.
- SMTP is disabled by default; sending requires an approval. Message-ID is deterministic per approval; automatic retries are not performed.

### 6.4 Logs

- Application logs: timestamp, level, logger, message, request id, method/path (no query strings with secrets), status, duration. No bodies, CV text, email addresses, phone numbers, or tokens.
- Audit log: entity IDs, action, summary, structured metadata. May contain a company name or document ID; it is local and exportable.
- Model calls: no prompt/completion text, only hashes and counts.
- Source runs: error category and a redacted message; no response bodies.

### 6.5 Retention and deletion

- Default retention: indefinite while the user keeps the data; run history 90 days (configurable); logs 14 days; backups 30 days (configurable).
- Delete-all removes DB, files, exports, keys, config, WAL/SHM, and logs; it enables `PRAGMA secure_delete=ON`, checkpoints WAL, and `VACUUM`s. Backups are listed and must be deleted explicitly. Backups are **key-free by default** (secrets must be re-entered); a backup does not silently decrypt secrets.
- Individual fact/document deletes are soft where audit/claims require it; hard delete is available with a warning and referential checks.
- Export is complete: JSON + markdown + files + audit + approvals + applications. A `--redact` option omits contacts/email bodies by default for sharing.

## 7. Legal and platform constraints

### 7.1 Source access

- Respect `robots.txt`, terms of service, rate limits, and API agreements.
- Prefer official APIs, RSS, email alerts, and direct ATS/company pages.
- No mass scraping, no fake accounts, no CAPTCHA bypass, no anti-bot evasion, no proxy rotation, no account sharing.
- LinkedIn and Indeed are **user-assisted only**. Scout does not log in, scrape, or automate them. This follows their public terms, which prohibit bots/automation/scraping on their services.
- Israeli boards (AllJobs, Drushim, JobMaster, JobNet, Janglo, Nefesh B'Nefesh) are assisted unless a public API/feed explicitly permits otherwise. Their robots.txt files were checked during planning; several disallow search/API paths. Scout does not crawl them. Pasting a restricted URL stores the URL and user-provided text only when `allow_manual_fetch=false`; no HTTP request is made.
- Comeet career pages require a company token and are accessed through the public careers API; users configure their own companies.
- The user is responsible for complying with a source's terms when they paste or import content. Scout records the source and the access mode.

### 7.2 Auto-apply

- Scout does not auto-submit to LinkedIn/Indeed or any third-party form in v1.
- `submit_application` returns an `open_url` descriptor; the human submits.
- No form-filling browser automation, no stealth, no CAPTCHA solving.
- Reasons: platform terms, account risk, accuracy, and the product's trust stance. If a future ATS offers a documented application API with user consent, it would be a separate, explicit integration with approval and audit.

### 7.3 Privacy law

- **Israel:** the Privacy Protection Law, 5741-1981 and its regulations, including Amendment 13 (in force 2025) which strengthens breach notification, data-subject rights, and transfer rules, apply to personal data held by an individual/organisation. Scout is local and single-user; the user is the controller of their own data. Data minimisation, purpose limitation, security, access, and deletion are implemented as product features. Database registration/notification obligations depend on the user's situation and are not determined by Scout. Breach notification timelines are a user/legal responsibility; Scout provides the audit trail to investigate.
- **EU/UK GDPR** (if in scope): lawful basis, data minimisation, storage limitation, integrity/confidentiality, access/portability/erasure, and processor obligations if a model provider is used. Scout provides export/delete and a local data map; the user chooses processors. A consumer model endpoint may not offer a DPA; do not assume one. International transfers are the user's choice of provider.
- **CCPA/CPRA** (if in scope): no sale/share, no telemetry, access/delete. Local-only design simplifies compliance, but it is not a certification.
- Scout does not provide legal advice or certification. The README links to a data map and the user's responsibilities.

### 7.4 Employment and anti-discrimination

- Scout does not infer or use protected characteristics (age, sex, race, religion, disability, national origin, marital status, pregnancy, etc.) in scoring.
- Language and work authorization are user-declared constraints; they are job requirements, not proxies for protected traits.
- The user controls what to disclose. Scout will not fabricate eligibility or hide a requirement.
- No "hidden" candidate scoring or shadow profiles.

### 7.5 Consumer protection and claims

- Scout does not guarantee interviews, offers, ATS passage, or salary outcomes.
- The match score is an internal decision aid, not an employer's ATS score.
- Generated documents are drafts; the user is responsible for their accuracy and for what they send.
- Pricing (free/MIT) and limitations are stated clearly; no dark patterns.

## 8. Secure development

- CI: lint, type check, unit/integration tests, dependency audit (high/critical blocking), secret scan (gitleaks or GitHub secret scanning), no secrets in repo, pinned Actions/digests, `npm ci --ignore-scripts`, SBOM on release.
- Threat-model review for new adapters and outbound actions.
- Dependency updates via Dependabot; pinned major versions; lockfiles for npm.
- No `eval`, no dynamic code execution, no shell invocation with user input. Subprocess use is limited to optional document parsing with argument lists and timeouts.
- SQL is parameterized; no string interpolation of user values.
- File operations use resolved paths and a single storage root.
- Security headers and CSP tested.
- Fuzz/property tests for URL validation, HTML normalization, claim validation, and state machines.
- A `SECURITY.md` with a private reporting path and a 90-day disclosure target.

## 9. Incident response (personal deployment)

1. Stop the server and worker.
2. Preserve the DB/logs if the incident is under investigation; otherwise rotate credentials (source APIs, SMTP/IMAP, LLM) and the local encryption key.
3. If the token/key leaked: rotate, invalidate sessions, check audit for unexpected approvals/exports.
4. If a document was sent in error: contact the recipient; Scout cannot unsend. Record the incident in notes.
5. Restore from a known-good backup if data integrity is affected; verify schema and evidence hashes.
6. Document the cause and add a regression test.

## 10. Residual risks (explicit)

- **Local DB is not encrypted by default.** Anyone with file access to the user account can read it. Full-disk encryption or OS permissions are the mitigation; an encrypted vault is future work.
- **Browser extensions** can read page content and local app data if permitted. Scout cannot defend a compromised browser.
- **Model provider** may retain/train on data depending on its policy; the user chooses the provider.
- **Source changes** can break adapters or return wrong data; health/fixtures mitigate but do not eliminate.
- **HTML parsing** of untrusted documents can have parser bugs; run with limits and keep dependencies updated.
- **SSRF** is mitigated but DNS rebinding is a complex class; the implementation resolves and rejects private IPs (including IPv4-mapped IPv6, decimal/octal forms, link-local/metadata, and 100.64/10), disables redirects to private ranges, and documents the residual risk. The model base URL goes through the same guard.
- **Audit is not tamper-evident.** It is append-only by application convention; a local user/malware with DB access can rewrite it. Hash chaining is a follow-up.
- **"No fabrication" is not a guarantee.** The validator reduces ungrounded claims; human review and approval remain required.
- **Terms of service** can change; the registry records the access mode and the user must review sources. Scout defaults to assisted when uncertain.
- **No legal certification.** The user is responsible for their jurisdiction and platform terms.

## 11. Security acceptance tests

1. Remote bind without a token refuses to start (or binds localhost only) with a clear message.
2. A request with a missing/invalid bearer gets 401; timing-safe comparison is used.
3. A mutation without `X-Scout-Client`/bearer gets 403.
4. A wrong `Host` or mismatched `Origin` gets 403.
5. A manual import of `http://127.0.0.1`, `http://169.254.169.254`, `file://`, an IPv4-mapped IPv6 private address, a decimal IP, or a redirect to a private IP is rejected. Restricted hosts make zero outbound calls.
6. A 30 MB upload is rejected; an `.exe` is rejected; a filename with `../` is sanitized.
7. A secret value never appears in logs, API responses, audit, or export.
8. A malicious job description with `<script>` is rendered inert; CSP blocks inline script.
9. An agent/service actor cannot decide; a worker cannot execute without an approved approval.
10. A payload or document content change after approval returns 409 and does not execute; concurrent double-execute produces one side effect.
11. `scout export` omits secrets and includes a clear warning about personal data; a key-free backup cannot decrypt secrets.
12. Delete-all removes data, keys, WAL/SHM, and logs; a raw-file scan does not recover deleted PII from free pages.
13. A crafted `mailto:`/`open_url` with cc/bcc/CRLF/custom scheme is rejected or stripped; "opened" is not recorded as "submitted".
14. A model pre-flight sends no contact fields; a prompt injection in job text cannot create a fact or bypass claim validation.
15. Delete-all removes data and keys; a subsequent start creates a fresh install.
