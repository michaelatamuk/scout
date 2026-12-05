# Security, privacy and legal critique

**Reviewer role:** security/privacy/legal (not formal legal advice)
**Verdict:** conditional pass. The compliance architecture is credible and the approval design is above market; five blockers and several overclaims must be fixed.

## Blockers

1. **Assisted/manual boundary leaks into restricted hosts.** Pasting a LinkedIn/Indeed URL into the manual importer would fetch the page, contradicting "no automated access". Add per-source `allow_manual_fetch=false` for restricted hosts; store URL + pasted text only; test zero outbound calls.
2. **"Human approval" is not anchored to a human.** Accepting `actor` from the body is spoofable on localhost. Derive the principal server-side; require step-up for decide/execute/delete-all; validate `Host` to reduce DNS rebinding; be honest that loopback single-user has residual risk.
3. **`open_url` / `mailto` are execution channels.** Restrict to http/https, block private/IPv6-mapped/decimal IPs, no auto-open, display punycode host. Build mailto from structured allowlisted fields and preview it; reject cc/bcc/CRLF injection. Do not describe "opened" as verified submission.
4. **Erasure is incomplete.** SQLite free pages, WAL/SHM, logs, exports, backups, service-worker cache. Enable `secure_delete`, checkpoint/VACUUM, delete backups explicitly, and make backups key-free by default.
5. **"No fabrication by construction" is an overclaim.** The validator is heuristic; state "designed to reduce ungrounded claims; human review required." This is the largest consumer-protection exposure.
6. **IMAP is an unminimised mailbox copy.** Store snippets + links by default, allowlisted senders, `BODY.PEEK`, short TTL, and add email/contact tables to the data map.

## Should-change

- Approval integrity: include per-document content hashes and job URL hash; compare-and-set execute; deterministic `Message-ID`; accept that SMTP at-most-once is impossible without provider support — no automatic retry.
- Audit: hash-chain or soften "tamper-evident". Local admin can rewrite SQLite.
- Data map/export: include email, contacts, notes, raw JSON; add redacted export; retention per table.
- SSRF: mapped IPv6, decimal/octal IPs, userinfo, connection pinning; apply to model base URL.
- Uploads: sandbox PDF/DOCX parsing; zip-bomb/XXE tests; size caps.
- Supply chain: high/critical advisories blocking, pinned Actions/digests, `npm ci --ignore-scripts`, SBOM, signed releases.
- Legal specificity: Israeli Amendment 13 (2025), GDPR lawful basis/processor/transfer, CCPA noise, anti-discrimination (do not infer the candidate's visa).
- Ops: token via `EnvironmentFile`, not `Environment=`; real Windows ACL implementation; breach notification.
- Incident response: session epoch/revocation, evidence preservation before delete, breach timelines.

## What changed in the plan

- `allow_manual_fetch` per source and no-fetch imports for LinkedIn/Indeed/restricted boards.
- Server-derived actor; step-up for high-risk decisions; Host validation; residual-risk disclosure.
- Open-URL/mailto sanitization, no auto-open, no cc/bcc, explicit "opened" vs "submitted".
- `secure_delete`, WAL checkpoint/VACUUM, backup key exclusion by default, explicit backup deletion, export redaction option.
- Fabrication language softened across README/plan.
- IMAP minimization and TTL; data map includes email/contacts/notes/raw JSON.
- SSRF matrix expanded; model base URL guarded; parser sandboxing documented; supply chain hardening.
- Israeli Amendment 13 and GDPR processor/transfer caveats added; anti-discrimination note added.
- Security tests expanded.

## Deferred

Hash-chained audit, signed exports, OS keychain for the key, encrypted vault, and formal legal review. These are stated as not implemented, not claimed.
